DROP TABLE IF EXISTS $schema_name.$table_name;
CREATE TABLE $schema_name.$table_name (
      facility_name_id varchar
	   ,geom geometry(Point,4326)
	   ,latitude float
	   ,longitude float
	   ,name varchar
	   ,address1 varchar
	   ,address2 varchar
	   ,city varchar
	   ,state varchar
	   ,zip varchar
	   ,country varchar
	  );
