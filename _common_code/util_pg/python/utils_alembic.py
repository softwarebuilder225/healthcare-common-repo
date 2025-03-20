def create_table_safely(table_name, columns, constraints, schema):
    """
    Safely creates a table if it doesn't already exist in the specified schema.
    
    Args:
        table_name (str): Name of the table to create
        columns (list): List of SQLAlchemy Column objects
        constraints (list): List of SQLAlchemy Constraint objects
        schema (str): Schema name where the table should be created
    """
    from sqlalchemy import inspect
    from alembic import op
    
    inspector = inspect(op.get_bind())
    tables = inspector.get_table_names(schema=schema)
    
    if table_name not in tables:
        try:
            op.create_table(
                table_name,
                *columns,
                *constraints,
                schema=schema
            )
            print(f"Created table {table_name} in schema {schema}")
        except Exception as e:
            print(f"Error creating table {table_name} in schema {schema}: {e}")
            raise
    else:
        print(f"Table {table_name} already exists in schema {schema}, skipping")