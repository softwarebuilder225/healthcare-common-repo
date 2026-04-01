from alembic import op
import sqlalchemy as sa
from sqlalchemy import text, inspect
import hashlib


def _parse_fk_constraint(constraint):
    """
    Extract (local_cols, referent_schema, referent_table, remote_cols) from a
    ForeignKeyConstraint whose colspecs may be 'schema.table.col' or 'table.col'.
    """
    local_cols = list(constraint.column_keys)
    remote_cols = []
    referent_schema = None
    referent_table = None

    for fk in constraint.elements:
        parts = fk._colspec.split('.')
        if len(parts) == 3:
            referent_schema, referent_table = parts[0], parts[1]
            remote_cols.append(parts[2])
        elif len(parts) == 2:
            referent_table = parts[0]
            remote_cols.append(parts[1])
        else:
            remote_cols.append(parts[0])

    return local_cols, referent_schema, referent_table, remote_cols


def _fk_signature(fk_dict):
    """
    Build a comparable signature from an inspector FK dict so we can match
    unnamed FKs by structure rather than by name.
    """
    return (
        frozenset(fk_dict['constrained_columns']),
        fk_dict.get('referred_schema'),
        fk_dict['referred_table'],
        frozenset(fk_dict['referred_columns']),
        (fk_dict.get('options') or {}).get('ondelete', '').upper() or None,
        (fk_dict.get('options') or {}).get('onupdate', '').upper() or None,
    )


def _create_missing_foreign_keys(table_name, constraints, schema, inspector):
    """
    For an existing table, reconcile ForeignKeyConstraints against the DB:

    - Named FKs: no-op if a FK with that name already exists.
    - Unnamed FKs (name=None in code): matched by structural signature
      (local cols, referent table/schema, remote cols, ondelete, onupdate).
      An existing FK whose name is NOT in `defined_fk_names` AND whose
      signature does NOT match any defined unnamed FK is considered stale and
      is dropped. This avoids dropping-and-recreating on every run.
    """
    existing_fks = inspector.get_foreign_keys(table_name, schema=schema)

    # Names explicitly defined in the migration constraints
    defined_fk_names = {
        c.name for c in constraints
        if isinstance(c, sa.ForeignKeyConstraint) and c.name is not None
    }

    # Structural signatures of all unnamed constraints we want to have
    desired_unnamed_sigs = set()
    for c in constraints:
        if isinstance(c, sa.ForeignKeyConstraint) and c.name is None:
            local_cols, referent_schema, referent_table, remote_cols = _parse_fk_constraint(c)
            desired_unnamed_sigs.add((
                frozenset(local_cols),
                referent_schema,
                referent_table,
                frozenset(remote_cols),
                (c.ondelete or '').upper() or None,
                (c.onupdate or '').upper() or None,
            ))

    # Drop FKs that are neither explicitly named by us nor structurally matching
    # one of our desired unnamed FKs.
    for fk in existing_fks:
        if fk['name'] is None or fk['name'] in defined_fk_names:
            continue
        if _fk_signature(fk) in desired_unnamed_sigs:
            # This auto-named FK already matches what we want — keep it silently
            continue
        op.drop_constraint(fk['name'], table_name, schema=schema, type_='foreignkey')
        print(f"Dropped stale FK {fk['name']} from {schema}.{table_name}")

    # Refresh after drops
    existing_fks_after = inspector.get_foreign_keys(table_name, schema=schema)
    existing_fk_names_after = {fk['name'] for fk in existing_fks_after if fk['name'] is not None}
    existing_unnamed_sigs_after = {_fk_signature(fk) for fk in existing_fks_after}

    for constraint in constraints:
        if not isinstance(constraint, sa.ForeignKeyConstraint):
            continue

        constraint_name = constraint.name
        local_cols, referent_schema, referent_table, remote_cols = _parse_fk_constraint(constraint)

        if constraint_name is not None:
            if constraint_name in existing_fk_names_after:
                continue
        else:
            sig = (
                frozenset(local_cols),
                referent_schema,
                referent_table,
                frozenset(remote_cols),
                (constraint.ondelete or '').upper() or None,
                (constraint.onupdate or '').upper() or None,
            )
            if sig in existing_unnamed_sigs_after:
                continue

        try:
            op.create_foreign_key(
                constraint_name,
                table_name, referent_table,
                local_cols, remote_cols,
                source_schema=schema,
                referent_schema=referent_schema,
                ondelete=constraint.ondelete,
                onupdate=constraint.onupdate,
            )
            print(f"Created FK constraint {constraint_name or '(unnamed)'} on {local_cols} -> {schema}.{table_name}")
        except Exception as e:
            if 'already exists' in str(e).lower() or 'duplicate' in str(e).lower():
                print(f"FK constraint {constraint_name or '(unnamed)'} already exists (caught exception), skipping")
            else:
                raise


def create_table_safely(table_name, columns, constraints, schema):
    """
    Safely creates a table if it doesn't already exist in the specified schema.
    If the table already exists, checks for any missing ForeignKeyConstraints
    (e.g. cascade-deleted when a referenced table was dropped) and creates them.
    
    Args:
        table_name (str): Name of the table to create
        columns (list): List of SQLAlchemy Column objects
        constraints (list): List of SQLAlchemy Constraint objects
        schema (str): Schema name where the table should be created
    """
    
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
        _create_missing_foreign_keys(table_name, constraints, schema, inspector)


def create_index_if_not_exists(index_name, table_name, columns, schema=None, **kwargs):
    """
    Create an index only if it doesn't already exist.
    
    Parameters:
    - index_name: Name of the index to create
    - table_name: Name of the table to create the index on
    - columns: List of column names to include in the index
    - schema: Optional schema name
    - **kwargs: Additional parameters to pass to create_index (like postgresql_using)
    """
    # Check if index exists
    query = text(f"""
        SELECT EXISTS (
            SELECT 1
            FROM pg_indexes 
            WHERE indexname = '{index_name}'
            AND tablename = '{table_name}'
            {"AND schemaname = '" + schema + "'" if schema else ""}
        )
    """)
    
    # Execute the query
    exists = op.get_bind().execute(query).scalar()
    
    if not exists:
        # Create the index only if it doesn't exist
        op.create_index(index_name, table_name, columns, schema=schema, **kwargs)
        print(f"Created index {schema+'.' if schema else ''}{index_name} on table {schema+'.' if schema else ''}{table_name}")
    else:
        print(f"Index {schema+'.' if schema else ''}{index_name} already exists on table {schema+'.' if schema else ''}{table_name}, skipping")

def create_lower_index_if_not_exists(index_name, table_name, column, schema=None):
    """
    Create a case-insensitive index using LOWER() function if it doesn't already exist.
    
    Parameters:
    - index_name: Name of the index to create
    - table_name: Name of the table to create the index on
    - column: Column name to apply the LOWER() function to
    - schema: Optional schema name
    """
    # Check if index exists
    query = text(f"""
        SELECT EXISTS (
            SELECT 1
            FROM pg_indexes 
            WHERE indexname = '{index_name}'
            AND tablename = '{table_name}'
            {"AND schemaname = '" + schema + "'" if schema else ""}
        )
    """)
    
    # Execute the query
    exists = op.get_bind().execute(query).scalar()
    
    if not exists:
        # Create the LOWER index using raw SQL
        create_idx_sql = text(f"""
            CREATE INDEX {index_name} ON {schema+'.' if schema else ''}{table_name} (LOWER({column}))
            WHERE {column} IS NOT NULL
        """)
        
        # Execute the index creation
        op.execute(create_idx_sql)
        print(f"Created LOWER index {schema+'.' if schema else ''}{index_name} on table {schema+'.' if schema else ''}{table_name}({column})")
    else:
        print(f"Index {schema+'.' if schema else ''}{index_name} already exists on table {schema+'.' if schema else ''}{table_name}, skipping")

        
def create_enum_if_not_exists(name, values, schema):
    conn = op.get_bind()
    
    # Check if enum exists - use text() to make it executable
    sql = text(
        f"SELECT 1 FROM pg_type t JOIN pg_namespace n ON n.oid = t.typnamespace "
        f"WHERE t.typname = '{name}' AND n.nspname = '{schema}';"
    )
    result = conn.execute(sql).scalar()
    
    # Create if it doesn't exist
    if not result:
        values_str = ", ".join(f"'{v}'" for v in values)
        op.execute(f"CREATE TYPE {schema}.{name} AS ENUM ({values_str});")
        return True
    return False

def get_unique_constraints_and_indexes(schemas=None):
    """
    Get all unique constraints and existing indexes for all tables in the given schemas.
    
    Args:
        schemas (list, optional): List of schema names to check. If None, checks all schemas.
    
    Returns:
        dict: Dictionary with unique constraints and existing indexes by table
    """
    # Get database connection
    conn = op.get_bind()
    
    # Build schema filter
    schema_filter = "TRUE"
    params = {}
    if schemas:
        schema_filter = "nsp.nspname = ANY(:schemas)"
        params = {"schemas": schemas}
    
    # Query to get all unique constraints
    constraint_query = f"""
    SELECT 
        nsp.nspname AS schema_name,
        rel.relname AS table_name,
        con.conname AS constraint_name,
        array_agg(att.attname ORDER BY array_position(con.conkey, att.attnum)) AS column_names
    FROM 
        pg_constraint con
        JOIN pg_class rel ON rel.oid = con.conrelid
        JOIN pg_namespace nsp ON nsp.oid = rel.relnamespace
        JOIN pg_attribute att ON att.attrelid = rel.oid AND att.attnum = ANY(con.conkey)
    WHERE 
        con.contype = 'u'
        AND {schema_filter}
    GROUP BY 
        nsp.nspname, rel.relname, con.conname;
    """
    
    # Revised query to get all existing indexes - fixed column references
    index_query = f"""
    SELECT 
        schemaname AS schema_name,
        t.relname AS table_name,
        i.relname AS index_name,
        array_agg(a.attname ORDER BY array_position(ix.indkey, a.attnum)) AS column_names
    FROM 
        pg_index ix
        JOIN pg_class i ON i.oid = ix.indexrelid
        JOIN pg_class t ON t.oid = ix.indrelid
        JOIN pg_namespace n ON n.oid = t.relnamespace
        JOIN pg_attribute a ON a.attrelid = t.oid AND a.attnum = ANY(ix.indkey)
    WHERE 
        n.nspname = ANY(ARRAY(SELECT nspname FROM pg_namespace WHERE {schema_filter}))
        AND i.relkind = 'i'
        AND ix.indisprimary = false
    GROUP BY 
        schemaname, t.relname, i.relname;
    """
    
    # Execute the queries
    constraints_result = conn.execute(sa.text(constraint_query), params)
    
    # Process unique constraints
    result = {}
    for row in constraints_result:
        key = f"{row.schema_name}.{row.table_name}"
        if key not in result:
            result[key] = {"unique_constraints": [], "existing_indexes": []}
        
        result[key]["unique_constraints"].append({
            "name": row.constraint_name,
            "columns": row.column_names
        })
    
    # The index query needs to be modified because the original has an error
    # Let's use a simpler and more reliable query for indexes
    index_query = f"""
    SELECT
        n.nspname AS schema_name,
        t.relname AS table_name,
        i.relname AS index_name,
        array_agg(a.attname ORDER BY k.i) AS column_names
    FROM
        pg_index ix
        JOIN pg_class i ON i.oid = ix.indexrelid
        JOIN pg_class t ON t.oid = ix.indrelid
        JOIN pg_namespace n ON n.oid = t.relnamespace
        JOIN LATERAL unnest(ix.indkey) WITH ORDINALITY AS k(attnum, i) ON TRUE
        JOIN pg_attribute a ON a.attrelid = t.oid AND a.attnum = k.attnum
    WHERE
        n.nspname = ANY(ARRAY(SELECT nspname FROM pg_namespace WHERE {schema_filter}))
        AND i.relkind = 'i'
        AND NOT ix.indisprimary
    GROUP BY
        n.nspname, t.relname, i.relname;
    """
    
    # Execute the improved index query
    indexes_result = conn.execute(sa.text(index_query), params)
    
    # Process existing indexes
    for row in indexes_result:
        key = f"{row.schema_name}.{row.table_name}"
        if key not in result:
            result[key] = {"unique_constraints": [], "existing_indexes": []}
        
        result[key]["existing_indexes"].append({
            "name": row.index_name,
            "columns": row.column_names
        })
    
    return result


def create_indexes_for_unique_constraints(constraints_and_indexes, specific_table=None, specific_schema=None):
    """
    Create individual and composite indexes for unique constraint columns if they don't exist yet.
    
    Args:
        constraints_and_indexes (dict): Dictionary from get_unique_constraints_and_indexes
        specific_table (str, optional): Only process this specific table
        specific_schema (str, optional): Only process tables in this specific schema
    """
    # Check if specific_table is used - if so, we need a fully qualified table key
    if specific_table and specific_schema:
        specific_key = f"{specific_schema}.{specific_table}"
        if specific_key not in constraints_and_indexes:
            print(f"Warning: Table {specific_key} not found in constraints_and_indexes dictionary")
            return
    
    for table_key, data in constraints_and_indexes.items():
        schema_name, table_name = table_key.split(".")
        
        # Skip if not matching specific schema/table filter
        if specific_schema and schema_name != specific_schema:
            continue
        if specific_table and table_name != specific_table:
            continue
               
        # Get existing index columns as sets for better comparison
        existing_index_columns = []
        for idx in data["existing_indexes"]:
            existing_index_columns.append(set(idx["columns"]))
            # Also add each column individually for single-column index detection
            for col in idx["columns"]:
                existing_index_columns.append({col})
                
        # Process each unique constraint
        for constraint in data["unique_constraints"]:
            constraint_name = constraint["name"]
            column_names = constraint["columns"]
                        
            # Create individual indexes for each column
            for column in column_names:
                column_set = {column}
                if column_set in existing_index_columns:
                    print(f"  - Skipping index for {column} - already exists")
                    continue
                    
                index_name = f"idx_{table_name}_{column}"
                
                # Truncate if too long (PostgreSQL limit is 63 bytes)
                if len(index_name) > 60:
                    # Use MD5 hash for consistency
                    hash_suffix = hashlib.md5(column.encode()).hexdigest()[:8]
                    index_name = f"idx_{table_name[:20]}_{hash_suffix}"
                
                try:
                    op.create_index(
                        index_name,
                        table_name,
                        [column],
                        schema=schema_name
                    )
                    print(f"Created index {index_name} on {table_key}.{column}")
                    # Add to existing indexes to prevent duplicate creation
                    existing_index_columns.append(column_set)
                except Exception as e:
                    print(f"Error creating index {index_name}: {e}")
            
            # Create composite index if it doesn't exist yet
            columns_set = set(column_names)
            if len(column_names) > 1:  # Only create composite indexes for multiple columns
                if columns_set in existing_index_columns:
                    print(f"  - Skipping composite index for {columns_set} - already exists")
                else:
                    # For composite indexes with many columns, use a hash to keep the name short
                    columns_str = "_".join(sorted(column_names))  # Sort for consistency
                    hash_suffix = hashlib.md5(columns_str.encode()).hexdigest()[:8]
                    comp_index_name = f"idx_{table_name[:20]}_comp_{hash_suffix}"
                    
                    try:
                        op.create_index(
                            comp_index_name,
                            table_name,
                            column_names,
                            schema=schema_name
                        )
                        print(f"Created composite index {comp_index_name} on {table_key} for {', '.join(column_names)}")
                        # Add to existing indexes to prevent duplicate creation
                        existing_index_columns.append(columns_set)
                    except Exception as e:
                        print(f"Error creating composite index {comp_index_name}: {e}")


def create_postgis_index_if_not_exists(index_name, table_name, column, schema=None, 
                                     method='GIST', srid=4326, spatial_func='ST_Point'):
    """
    Create a PostGIS spatial index if it doesn't already exist.
    
    Parameters:
    - index_name: Name of the index to create
    - table_name: Name of the table to create the index on
    - column: List or tuple containing longitude and latitude column names
    - schema: Optional schema name
    - method: Spatial indexing method (default: GIST)
    - srid: Spatial reference ID (default: 4326 for WGS84)
    - spatial_func: PostGIS function to use (default: ST_Point)
    """
    # Check if PostGIS extension is installed
    postgis_check = text("SELECT 1 FROM pg_extension WHERE extname = 'postgis'")
    postgis_exists = op.get_bind().execute(postgis_check).scalar()
    
    if not postgis_exists:
        op.execute("CREATE EXTENSION IF NOT EXISTS postgis")
        print("Created PostGIS extension")
    
    # Check if index exists
    query = text(f"""
        SELECT EXISTS (
            SELECT 1
            FROM pg_indexes 
            WHERE indexname = '{index_name}'
            AND tablename = '{table_name}'
            {"AND schemaname = '" + schema + "'" if schema else ""}
        )
    """)
    
    # Execute the query
    exists = op.get_bind().execute(query).scalar()
    
    if not exists:
        # For column format, we expect: ["longitude", "latitude"]
        if isinstance(column, (list, tuple)) and len(column) == 2:
            lon_col, lat_col = column
            # Create the spatial index - FIXED SQL SYNTAX
            create_idx_sql = text(f"""
                CREATE INDEX {index_name}
                ON {schema+'.' if schema else ''}{table_name}
                USING {method} 
                (ST_SetSRID(ST_MakePoint({lon_col}, {lat_col}), {srid}))
            """)
        else:
            # Assume it's a single geometry column
            create_idx_sql = text(f"""
                CREATE INDEX {index_name}
                ON {schema+'.' if schema else ''}{table_name}
                USING {method} 
                ({column})
            """)
        
        # Execute the index creation
        op.execute(create_idx_sql)
        print(f"Created spatial index {schema+'.' if schema else ''}{index_name} on table {schema+'.' if schema else ''}{table_name}")
    else:
        print(f"Index {schema+'.' if schema else ''}{index_name} already exists on table {schema+'.' if schema else ''}{table_name}, skipping")


def create_postgis_location_index(schema, table_name, lon_column='longitude', lat_column='latitude'):
    """
    Create a spatial index for location data in a table with longitude and latitude columns.
    This is a convenience function specifically for bounding box queries.
    
    Parameters:
    - schema: Schema name
    - table_name: Table name
    - lon_column: Name of the longitude column (default: 'longitude')
    - lat_column: Name of the latitude column (default: 'latitude')
    """
    index_name = f"idx_{table_name}_location_gist"
    
    # If the index name is too long, truncate it
    if len(index_name) > 63:
        table_short = table_name[:20]
        index_name = f"idx_{table_short}_loc_gist"
    
    # Fixed: Don't pass spatial_func parameter since we're constructing the complete function call
    create_postgis_index_if_not_exists(
        index_name=index_name,
        table_name=table_name,
        column=[lon_column, lat_column],
        schema=schema,
        method='GIST',
        srid=4326
    )
    
    return index_name


def create_foreign_key_safely(constraint_name, source_table, referent_table, 
                              local_cols, remote_cols, ondelete='CASCADE',
                              source_schema=None, referent_schema=None):
    """
    Safely creates a foreign key constraint if it doesn't already exist.
    This is useful for handling circular foreign key relationships where tables
    must be created before their cross-referencing foreign keys can be added.
    
    Args:
        constraint_name (str): Name of the foreign key constraint
        source_table (str): Name of the source table
        referent_table (str): Name of the referenced table
        local_cols (list): List of local column names
        remote_cols (list): List of remote column names
        ondelete (str): ON DELETE behavior (default: 'CASCADE')
        source_schema (str, optional): Schema of the source table
        referent_schema (str, optional): Schema of the referenced table
    """
    try:
        inspector = inspect(op.get_bind())
        foreign_keys = inspector.get_foreign_keys(source_table, schema=source_schema)
        fk_exists = any(fk['name'] == constraint_name for fk in foreign_keys)
        
        if not fk_exists:
            op.create_foreign_key(
                constraint_name,
                source_table, referent_table,
                local_cols, remote_cols,
                ondelete=ondelete,
                source_schema=source_schema,
                referent_schema=referent_schema
            )
            print(f"Created foreign key constraint {constraint_name} on {source_schema+'.' if source_schema else ''}{source_table}")
        else:
            print(f"Foreign key constraint {constraint_name} already exists on {source_schema+'.' if source_schema else ''}{source_table}, skipping")
    except Exception as e:
        if 'already exists' in str(e).lower() or 'duplicate' in str(e).lower():
            print(f"Foreign key constraint {constraint_name} already exists (caught exception), skipping")
        else:
            raise