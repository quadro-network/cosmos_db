from sqlalchemy import create_engine, Table, Column, Integer, String, MetaData, TIMESTAMP
from config import DB_URI
import logging

engine = create_engine(DB_URI)
metadata = MetaData()
blocks = Table(
    'blocks', metadata,
    Column('height', Integer, primary_key=True),
    Column('block_hash', String),
    Column('proposer', String),  # сохраняем operatorAddress
    Column('timestamp', TIMESTAMP)
)


metadata.create_all(engine)


# Проверка на существование блока
def is_block_exist(block_height: int) -> bool:
    with engine.connect() as conn:
        result = conn.execute(
            blocks.select().where(blocks.c.height == block_height)
        ).fetchone()
        return result is not None

def insert_block(block):
    from sqlalchemy.exc import SQLAlchemyError

    try:
        with engine.begin() as conn:
            conn.execute(
                blocks.insert().values(
                    height=block['height'],
                    block_hash=block['hash'],
                    proposer=block['proposer'],  # ⬅️ строка
                    timestamp=block['timestamp']
                )
            )
    except SQLAlchemyError as e:
        print(f"[!] SQLAlchemy insert failed for block {block.get('height')}: {e}")
