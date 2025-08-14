from sqlalchemy import create_engine, Table, Column, Integer, String, MetaData, JSON, TIMESTAMP
from config import DB_URI
import logging

engine = create_engine(DB_URI)
metadata = MetaData()

transactions = Table('transactions', metadata,
    Column('tx_hash', String, primary_key=True),
    Column('height', Integer),
    Column('status', String),
    Column('fee', String),
    Column('messages', JSON),
    Column('type', String),
    Column('time', TIMESTAMP)
)

metadata.create_all(engine)

def is_tx_exist(tx_hash):
    with engine.connect() as conn:
        result = conn.execute(transactions.select().where(transactions.c.tx_hash == tx_hash)).fetchone()
        return result is not None

def insert_transaction(tx):
    from sqlalchemy.exc import SQLAlchemyError

    try:
        with engine.begin() as conn:
            ins = transactions.insert().values(
                tx_hash=tx['hash'],
                height=tx['height'],
                status='success' if tx['code'] == 0 else 'fail',
                fee=f"{tx['fee']['amount']}{tx['fee']['denom']}",
                messages=tx['messages'],
                type=tx['messages'][0] if tx['messages'] else None,
                time=tx['timestamp']
            )
            conn.execute(ins)

    except SQLAlchemyError as e:
      logging.info(f"[TX] Inserting new transaction: {tx['hash']}")


