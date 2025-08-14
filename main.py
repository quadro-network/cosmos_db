from loader import poll_transactions, poll_blocks
import threading
import logging
if __name__ == "__main__":
    t1 = threading.Thread(target=poll_transactions)
    t2 = threading.Thread(target=poll_blocks)

    t1.start()
    t2.start()

    t1.join()
    t2.join()
logging.basicConfig(
    filename='logs_blocks_tx.log',
    level=logging.INFO,
    format='[%(asctime)s] [%(levelname)s] %(message)s',
    datefmt='%Y-%m-%d %H:%M:%S'
)