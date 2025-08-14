import base64
import time
import requests
from sqlalchemy import create_engine, text

LCD = "https://*.com"        
RPC = "https://*.com"      

DB_URL = "postgresql+psycopg2://user:password@IP:5432/superbase"
engine = create_engine(DB_URL, pool_pre_ping=True, future=True)

# ---------- HTTP helpers ----------
def rpc_get(path, params=None, timeout=15):
    r = requests.get(f"{RPC}{path}", params=params, timeout=timeout)
    r.raise_for_status()
    return r.json()

def lcd_get(path, params=None, timeout=15):
    r = requests.get(f"{LCD}{path}", params=params, timeout=timeout)
    r.raise_for_status()
    return r.json()

# ---------- codecs ----------
def hex_to_b64(hexs: str) -> str:
    return base64.b64encode(bytes.fromhex(hexs)).decode()

# ---------- chain lookups ----------
def get_block_proposer_consaddr_b64(height: int) -> str:
    blk = rpc_get("/block", params={"height": str(height)})
    proposer_hex = blk["result"]["block"]["header"]["proposer_address"]
    return hex_to_b64(proposer_hex)

def get_validatorset_entry(height: int, cons_addr_b64: str):
    page = 1
    while True:
        vs = rpc_get("/validators", params={"height": str(height), "per_page": "1000", "page": str(page)})
        vals = vs["result"].get("validators", [])
        if not vals:
            return None
        for v in vals:
            if hex_to_b64(v["address"].lower()) == cons_addr_b64:
                return v 
        total = int(vs["result"]["total"])
        if page * 1000 >= total:
            return None
        page += 1

def find_staking_validator_by_pubkey(pubkey_b64: str):
    
    next_key = None
    while True:
        params = {"pagination.limit": "200"}
        if next_key:
            params["pagination.key"] = next_key
        js = lcd_get("/cosmos/staking/v1beta1/validators", params=params)
        for val in js.get("validators", []):
            any_pk = val.get("consensus_pubkey") or {}
            if any_pk.get("key") == pubkey_b64:
                return val
        next_key = (js.get("pagination") or {}).get("next_key")
        if not next_key:
            return None

def find_operator_moniker_by_height(height: int):
    cons_b64 = get_block_proposer_consaddr_b64(height)
    vs_entry = get_validatorset_entry(height, cons_b64)
    if not vs_entry:
        return None, None
    pubkey_b64 = vs_entry["pub_key"]["value"]
    val = find_staking_validator_by_pubkey(pubkey_b64)
    if not val:
        return None, None
    operator = val.get("operator_address")
    moniker = (val.get("description") or {}).get("moniker")
    return operator, moniker

# ---------- DB  ----------
NEED_UPDATE_SQL = """
SELECT height
FROM blocks
WHERE proposer IS NULL
   OR proposer = ''
   OR lower(proposer) = 'unknown'
   OR proposer LIKE 'wardenvaloper%%'      -- если раньше записывали valoper вместо moniker
ORDER BY height DESC
LIMIT :lim
"""

UPDATE_SQL = "UPDATE blocks SET proposer = :value WHERE height = :height"

def fetch_heights(limit: int = 200):
    with engine.begin() as conn:
        rows = conn.execute(text(NEED_UPDATE_SQL), {"lim": limit}).fetchall()
    return [r[0] for r in rows]

def write_proposer(height: int, operator: str, moniker: str):
    value = f"operator={operator} | moniker={moniker}"
    with engine.begin() as conn:
        conn.execute(text(UPDATE_SQL), {"value": value, "height": height})
    print(f"[DB] height={height} -> proposer='{value}' записано")

# ---------- main ----------
def run_batch(limit: int = 5000, sleep_every: int = 100, sleep_sec: float = 0.1):
    heights = fetch_heights(limit=limit)
    if not heights:
        print("Нет строк для обновления.")
        return

  
    cache_pubkey_to_val = {}     
    cache_cons_to_pubkey = {}   

    for i, h in enumerate(heights, 1):
        try:
            
            if h in cache_cons_to_pubkey:
                pubkey_b64 = cache_cons_to_pubkey[h]
            else:
                cons_b64 = get_block_proposer_consaddr_b64(h)
                vs_entry = get_validatorset_entry(h, cons_b64)
                if not vs_entry:
                    print(f"[API] height={h} | proposer(consensus,b64)={cons_b64} | note=not in validatorset")
                    continue
                pubkey_b64 = vs_entry["pub_key"]["value"]
                cache_cons_to_pubkey[h] = pubkey_b64

          
            if pubkey_b64 in cache_pubkey_to_val:
                operator, moniker = cache_pubkey_to_val[pubkey_b64]
            else:
                val = find_staking_validator_by_pubkey(pubkey_b64)
                if not val:
                    print(f"[API] height={h} | pubkey={pubkey_b64} | note=staking validator not found")
                    continue
                operator = val.get("operator_address")
                moniker = (val.get("description") or {}).get("moniker")
                cache_pubkey_to_val[pubkey_b64] = (operator, moniker)

            print(f"[API] height={h} | operator={operator} | moniker={moniker}")
            if operator and moniker:
                write_proposer(h, operator, moniker)
        except Exception as e:
            print(f"[ERR] height={h} | {type(e).__name__}: {e}")

     
        if i % sleep_every == 0:
            time.sleep(sleep_sec)

if __name__ == "__main__":

    run_batch(limit=5000)
