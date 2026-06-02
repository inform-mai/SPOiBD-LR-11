import pandas as pd
import psycopg2
import time
import logging
from io import StringIO

logging.basicConfig(level=logging.INFO, format='%(message)s',
                    handlers=[logging.FileHandler('lab_report.log', encoding='utf-8'),
                              logging.StreamHandler()])
log = logging.getLogger(__name__)


def connect_db():
    conn = psycopg2.connect(host="localhost", database="ecommerce_lab",
                            user="postgres", password="12345")
    conn.autocommit = True
    return conn


def load_data(conn, csv_file):
    df = pd.read_csv(csv_file)
    log.info(f"Загружено строк из CSV: {len(df)}")

    cursor = conn.cursor()
    cursor.execute("DROP TABLE IF EXISTS orders")
    cursor.execute("""
        CREATE TABLE orders (
            user_id TEXT, product_id TEXT, category TEXT, subcategory TEXT,
            brand TEXT, price DECIMAL, discount DECIMAL, final_price DECIMAL,
            rating DECIMAL, review_count INT, stock INT, seller_id TEXT,
            seller_rating DECIMAL, purchase_date TEXT, shipping_time_days INT,
            location TEXT, device TEXT, payment_method TEXT,
            is_returned BOOLEAN, delivery_status TEXT
        )
    """)

    output = StringIO()
    df.to_csv(output, sep='\t', header=False, index=False, na_rep='\\N')
    output.seek(0)

    columns = ','.join(df.columns.tolist())
    cursor.copy_expert(
        f"COPY orders({columns}) FROM STDIN WITH (FORMAT csv, DELIMITER E'\\t', HEADER false, NULL '\\\\N')",
        output
    )

    conn.commit()
    log.info(f"Данные загружены в БД\n")


def run_queries(cursor, queries, label):
    log.info(f"{label}")
    times = []

    for i, query in enumerate(queries, 1):
        start = time.time()
        cursor.execute(query)
        result = cursor.fetchall()
        elapsed = time.time() - start
        times.append(elapsed)
        log.info(f"Запрос {i}: {elapsed:.5f} сек ({len(result)} строк)")

    log.info("")
    return times


def create_indexes(cursor):
    log.info("Создание индексов")

    indexes = [
        "CREATE INDEX idx_category ON orders(category)",
        "CREATE INDEX idx_brand ON orders(brand)",
        "CREATE INDEX idx_final_price ON orders(final_price)",
        "CREATE INDEX idx_rating ON orders(rating)",
        "CREATE INDEX idx_location ON orders(location)",
        "CREATE INDEX idx_seller_id ON orders(seller_id)",
        "CREATE INDEX idx_purchase_date ON orders(purchase_date)",
        "CREATE INDEX idx_is_returned ON orders(is_returned)",
        "CREATE INDEX idx_user_id ON orders(user_id)",
        "CREATE INDEX idx_payment_method ON orders(payment_method)",
        "CREATE INDEX idx_cat_price ON orders(category, final_price)",
        "CREATE INDEX idx_rating_reviews ON orders(rating, review_count)",
        "CREATE INDEX idx_brand_date ON orders(brand, purchase_date)"
    ]

    for idx_sql in indexes:
        cursor.execute(idx_sql)

    log.info("Индексы созданы\n")


def analyze_results(times_before, times_after):
    total_before = sum(times_before)
    total_after = sum(times_after)
    faster_count = sum(1 for i in range(len(times_before))
                       if times_after[i] < times_before[i])

    speedup = ((total_before - total_after) / total_before * 100) if total_before > 0 else 0

    log.info("РЕЗУЛЬТАТЫ:")
    log.info(f"Запросов ускорилось: {faster_count} из {len(times_before)}")
    log.info(f"Время без индексов: {total_before:.3f} сек")
    log.info(f"Время с индексами: {total_after:.3f} сек")
    log.info(f"Ускорение: {speedup:.1f}%\n")

    for i in range(len(times_before)):
        if times_after[i] < times_before[i]:
            diff = ((times_before[i] - times_after[i]) / times_before[i]) * 100
            log.info(f"Запрос {i + 1}: +{diff:.1f}% быстрее")
        else:
            log.info(f"Запрос {i + 1}: без улучшений")


def main():
    conn = connect_db()
    cursor = conn.cursor()

    load_data(conn, 'amazon_ecommerce_1M.csv')

    queries = [
        "SELECT * FROM orders WHERE category = 'Electronics' ORDER BY final_price DESC LIMIT 100",
        "SELECT * FROM orders WHERE rating >= 4.9 ORDER BY review_count DESC LIMIT 50",
        "SELECT * FROM orders WHERE final_price > 10000 ORDER BY final_price LIMIT 100",
        "SELECT * FROM orders WHERE brand = 'Apple' ORDER BY purchase_date DESC LIMIT 50",
        "SELECT * FROM orders WHERE location = 'Mumbai' ORDER BY user_id LIMIT 100",
        "SELECT * FROM orders WHERE is_returned = TRUE ORDER BY purchase_date LIMIT 50",
        "SELECT * FROM orders WHERE discount > 70 ORDER BY discount DESC LIMIT 100",
        "SELECT * FROM orders WHERE seller_id = (SELECT seller_id FROM orders LIMIT 1) ORDER BY price DESC LIMIT 50",
        "SELECT * FROM orders WHERE purchase_date > '2024-06-01' ORDER BY purchase_date DESC LIMIT 100",
        "SELECT * FROM orders WHERE category = 'Electronics' AND final_price > 5000 ORDER BY final_price LIMIT 50"
    ]

    times_before = run_queries(cursor, queries, "БЕЗ ИНДЕКСОВ")
    create_indexes(cursor)
    times_after = run_queries(cursor, queries, "С ИНДЕКСАМИ")
    analyze_results(times_before, times_after)

    cursor.close()
    conn.close()


if __name__ == "__main__":
    main()