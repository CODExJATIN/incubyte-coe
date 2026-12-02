import json

from capstone_contract import check_contract


def load_batch_file(connection, path):
    with open(path) as file:
        orders = json.load(file)
    check_contract(orders)
    create_tables(connection)
    stage_batch(connection, orders)
    connection.execute(
        """
        create or replace temp table changed_orders as
        select s.order_id
        from incoming_orders s
        left join orders o on o.order_id = s.order_id
        where o.order_id is null or s.updated_at > o.updated_at
        """
    )
    connection.execute("delete from order_lines where order_id in (select order_id from changed_orders)")
    connection.execute("insert into order_lines select * from incoming_lines where order_id in (select order_id from changed_orders)")
    connection.execute(
        """
        merge into orders o
        using incoming_orders s
        on o.order_id = s.order_id
        when matched and s.updated_at > o.updated_at then update set
            placed_at = s.placed_at,
            updated_at = s.updated_at,
            status = s.status,
            customer_id = s.customer_id,
            customer_name = s.customer_name,
            customer_city = s.customer_city
        when not matched then insert values (
            s.order_id, s.placed_at, s.updated_at, s.status, s.customer_id, s.customer_name, s.customer_city
        )
        """
    )
    connection.execute(
        """
        create or replace table daily_revenue as
        select cast(timezone('UTC', o.placed_at) as date) as order_date, sum(l.qty * l.price) as revenue
        from orders o
        join order_lines l on l.order_id = o.order_id
        where o.status <> 'cancelled'
        group by order_date
        """
    )


def stage_batch(connection, orders):
    connection.execute("create or replace temp table incoming_orders as select * from orders limit 0")
    connection.execute("create or replace temp table incoming_lines as select * from order_lines limit 0")
    for order in orders:
        customer = order.get("customer") or {}
        connection.execute(
            "insert into incoming_orders values (?, ?, ?, ?, ?, ?, ?)",
            [order["order_id"], order["placed_at"], order["updated_at"], order["status"], customer.get("id"), customer.get("name"), customer.get("city")],
        )
        for line in order.get("items") or []:
            connection.execute(
                "insert into incoming_lines values (?, ?, ?, ?, ?)",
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
