import time
import requests
from config import API_URL, API_URL_blocks, POLL_INTERVAL
from db_client import is_tx_exist, insert_transaction
from blocks_db import is_block_exist, insert_block
import logging

def poll_transactions():
    print("🔁 Starting transaction monitor...")
    while True:
        try:
            response = requests.get(API_URL)
            response.raise_for_status()
            txs = response.json().get('data', [])

            for tx in txs:
                if not is_tx_exist(tx['hash']):
                    print(f"[TX] Inserting new transaction: {tx['hash']}")
                    insert_transaction(tx)
                else:
                    print(f"[TX] Transaction already exists: {tx['hash']}")

        except Exception as e:
            print(f"[TX] Error fetching transactions: {e}")

        time.sleep(POLL_INTERVAL)

def poll_blocks():
    print("🔁 Starting block monitor...")
    while True:
        try:
            response = requests.get(API_URL_blocks)
            response.raise_for_status()
            blocks = response.json().get('data', [])

            print(f"[DEBUG] Fetched {len(blocks)} blocks")
            if isinstance(blocks[0], str):
                print("[DEBUG] Detected string hashes instead of full block objects")
                for block_hash in blocks:
                    block_resp = requests.get(f"{API_URL_blocks}/{block_hash}")
                    block_resp.raise_for_status()
                    block = block_resp.json()

                    save_block_if_new(block)
            else:
                for block in blocks:
                    save_block_if_new(block)

        except Exception as e:
            print(f"[BLK] Error fetching blocks: {e}")

        time.sleep(POLL_INTERVAL)

def save_block_if_new(block):
    try:
        if not is_block_exist(block['height']):            
            block_data = {
                'height': block['height'],
                'hash': block['hash'],
                'timestamp': block.get('timestamp'),
                'proposer': block.get('proposer', {}).get('operatorAddress', 'unknown')
            }

            insert_block(block_data)
            print(f"[BLK] Inserted block {block_data['height']}")
            logging.info(f"[TX] Inserting new transaction: {tx['hash']}")

        else:
            print(f"[BLK] Block {block['height']} already exists")
    except Exception as e:
        print(f"[BLK] Failed to process block: {e}")
