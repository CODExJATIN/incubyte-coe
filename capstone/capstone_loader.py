import json


def load_batch_file(connection, path):
    with open(path) as file:
        orders = json.load(file)
    create_tables(connection)
    for order in orders:
        customer = order.get("customer") or {}
        connection.execute(
            "insert into orders values (?, ?, ?, ?, ?, ?, ?)",
            [order["order_id"], order["placed_at"], order["updated_at"], order["status"], customer.get("id"), customer.get("name"), customer.get("city")],
        )
        for line in order.get("items") or []:
            connection.execute(
                "insert into order_lines values (?, ?, ?, ?, ?)",
                [order["order_id"], line["sku"], line.get("name"), line["qty"], line["price"]],
            )


def create_tables(connection):
    connection.execute(
        """
        create table if not exists orders (
            order_id bigint,
            placed_at timestamptz,
            updated_at timestamptz,
            status varchar,
            customer_id varchar,
            customer_name varchar,
            customer_city varchar
        )
        """
    )
    connection.execute(
        """
        create table if not exists order_lines (
            order_id bigint,
            sku varchar,
            name varchar,
            qty integer,
            price decimal(10, 2)
        )
        """
    )
