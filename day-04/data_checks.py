def null_rows(connection, table, column):
    return connection.execute(f'select count(*) from "{table}" where "{column}" is null').fetchone()[0]


def duplicate_values(connection, table, column):
    rows = connection.execute(
        f'select "{column}" from "{table}" group by "{column}" having count(*) > 1 order by "{column}"'
    ).fetchall()
    return [value for (value,) in rows]


def unexpected_values(connection, table, column, accepted):
    rows = connection.execute(
        f'select distinct "{column}" from "{table}" where "{column}" is not null and "{column}" not in (select unnest(?)) order by "{column}"',
        [accepted],
    ).fetchall()
    return [value for (value,) in rows]
