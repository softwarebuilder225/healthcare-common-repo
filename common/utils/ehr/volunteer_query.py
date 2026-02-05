import json
import logging
from typing import Dict, List, Set, Optional, Any, Union, Tuple, Type
from dataclasses import dataclass

from sqlalchemy import and_, case, not_, or_, func, select, text, Column, cast, Float, Integer, BigInteger, exists
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy.sql import Select
from sqlalchemy.sql.expression import BinaryExpression, TextClause, BooleanClauseList

from common.sqlalchemy_models.ehr.patschema import (
    Base, MyVolunteers, MyVolunteersConditions, MyVolunteersLabResults, MyVolunteersMedications, MyVolunteersVitalSigns, MyVolunteersNotes
)


logger = logging.getLogger(__name__)

@dataclass
class QueryColumn:
    type: str
    name: str
    display: str

    def to_dict(self) -> dict:
        # NOTE: need to add exceptional case for vs_result_value and lb_result_value
        return {
            'type': 'number' if self.name in ['vs_result_value', 'lb_result_value'] else self.type,
            'display': self.display
        }


@dataclass
class QueryTable:
    name: str
    display: str
    columns: List[QueryColumn]

    def to_dict(self) -> dict:
        return {
            'display': self.display,
            'columns': dict([
                (column.name, column.to_dict()) for column in self.columns
            ])
        }


@dataclass
class QueryCondition:
    table: str
    column: str
    comparator: str
    value: Optional[str]
    
    def is_negative_operator(self) -> bool:
        """Check if this condition uses a negative operator that should use NOT EXISTS"""
        return self.comparator in ("NOT IN",)


class VolunteerQueryBuilder:
    __tables: List[QueryTable] = []
    __table_structure: Dict[str, QueryTable] = {}
    __table_map: Dict[str, Base] = {}
    __schema_map: Dict[str, str] = {}

    __table_configs: Dict[str, Any] = {
        'Patient': {
            'model': MyVolunteers,
            'cols': {
                'race'      : 'Race',
                'ethnicity' : 'Ethinicity',
                'birthsex'  : 'Birth Sex',
                'gender'    : 'Gender',
                'age'       : 'Age',
            }
        },
        'Condition': {
            'model': MyVolunteersConditions,
            'cols': {
                'condition_name': 'Condition Name',
            }
        },
        'Lab Result': {
            'model': MyVolunteersLabResults,
            'cols': {
                'lb_name'           : 'Test Name',
                'lb_result_value'   : 'Test Value',
            }
        },
        'Medication': {
            'model': MyVolunteersMedications,
            'cols': {
                'med_name'  : 'Medication Name',
            }
        },
        'Clinical Note': {
            'model': MyVolunteersNotes,
            'cols': {
                'clinical_notes_text' : 'Clinical Note Text'
            }
        },
        'Vital Sign': {
            'model': MyVolunteersVitalSigns,
            'cols': {
                'vs_name'           : 'Test Name',
                'vs_result_value'   : 'Test Value',
            }
        }
    }

    def __init__(self):
        self.__build_table_map()

    def __build_table_map(self):
        """Initialize mapping between table names and their SQLAlchemy model classes"""
        for model_data in self.__table_configs.values():
            model_class = model_data['model']
            table_name = model_class.__table__.fullname
            self.__table_map[table_name] = model_class

            # Extract schema from table args
            schema = model_class.__table_args__[-1].get('schema') if isinstance(model_class.__table_args__[-1], dict) else None
            if schema:
                self.__schema_map[table_name] = schema

    @staticmethod
    def convert_to_query_model(table_display, model: Type[Base], cols: Dict[str, str]) -> QueryTable:
        return QueryTable(
            name=model.__table__.fullname,
            display=table_display,
            columns=[
                QueryColumn(
                    type=getattr(model, col_name).type.__visit_name__.lower(),
                    name=col_name,
                    display=col_display
                ) for col_name, col_display in cols.items()
            ]
        )

    @property
    def tables(self) -> List[QueryTable]:
        if not self.__tables:
            for table_display, model_data in self.__table_configs.items():
                self.__tables.append(self.__class__.convert_to_query_model(table_display, **model_data))

        return self.__tables

    @property
    def table_structure(self) -> Dict[str, dict]:
        if not self.__table_structure:
            for table in self.tables:
                self.__table_structure[table.name] = table.to_dict()

        return self.__table_structure

    def parse_query_params(self, query_params: Dict[str, Any]) -> Tuple[List[QueryCondition], List[str], List[int], List[int]]:
        """
        Parse query parameters from frontend into structured objects

        Args:
            query_params: Dict containing conditions, operators, and brackets

        Returns:
            Tuple of (conditions, operators, left_brackets, right_brackets)
        """
        conditions = []
        for condition_dict in query_params.get("conditions", []):
            conditions.append(QueryCondition(
                table=condition_dict["table"],
                column=condition_dict["column"],
                comparator=condition_dict["comparator"],
                value=condition_dict.get("value")
            ))

        operators = query_params.get("operators", [])
        left_brackets = query_params.get("left_brackets", [])
        right_brackets = query_params.get("right_brackets", [])

        return conditions, operators, left_brackets, right_brackets

    def get_column(self, table_name: str, column_name: str) -> Column:
        """
        Get SQLAlchemy Column object for a given table and column name

        Args:
            table_name: Full table name (schema.table_name)
            column_name: Column name

        Returns:
            SQLAlchemy Column object
        """
        model_class = self.__table_map.get(table_name)
        if not model_class:
            raise ValueError(f"Unknown table: {table_name}")

        column = getattr(model_class, column_name, None)
        if not column:
            raise ValueError(f"Unknown column {column_name} in table {table_name}")

        return column

    def convert_value_to_column_type(self, column: Column, value: str) -> Any:
        """
        Convert a string value to the appropriate type based on the column type
        
        Args:
            column: SQLAlchemy Column object
            value: String value to convert
            
        Returns:
            Converted value in the appropriate type
        """
        column_type = column.type
        
        # Handle Integer types
        if isinstance(column_type, (Integer, BigInteger)):
            try:
                return int(value)
            except (ValueError, TypeError):
                raise ValueError(f"Cannot convert '{value}' to integer for column {column.key}")
        
        # Handle Float types
        elif isinstance(column_type, Float):
            try:
                return float(value)
            except (ValueError, TypeError):
                raise ValueError(f"Cannot convert '{value}' to float for column {column.key}")
        
        # For other types, return as-is
        return value

    def build_numeric_comparison(self, column: Column, comparator: str, value: str) -> BinaryExpression:
        """
        Build a numeric comparison for a string column using CASE WHEN

        Args:
            column: SQLAlchemy Column object
            comparator: Comparison operator
            value: Value to compare against

        Returns:
            SQLAlchemy expression for the condition
        """
        try:
            float_value = float(value)
            # Use CASE expression to safely cast numeric strings to float
            case_expr = case(
                (func.regexp_match(column, '^[0-9]+(\\.[0-9]+)?$') != None, cast(column, Float)),  # condition and result
                else_=None  # default value if condition is not met
            )

            if comparator == ">":
                return case_expr > float_value
            elif comparator == "<":
                return case_expr < float_value
            elif comparator == ">=":
                return case_expr >= float_value
            elif comparator == "<=":
                return case_expr <= float_value
            else:
                raise ValueError(f"Unsupported numeric comparator: {comparator}")
        except ValueError:
            # If the value isn't numeric, return a condition that always evaluates to false
            return text("FALSE")

    def build_condition_expression(self, condition: QueryCondition) -> BinaryExpression:
        """
        Build a SQLAlchemy expression for a condition

        Args:
            condition: QueryCondition object

        Returns:
            SQLAlchemy expression for the condition
        """
        column = self.get_column(condition.table, condition.column)

        # Handle null comparisons
        if condition.comparator == "IS NULL":
            return column.is_(None)
        elif condition.comparator == "IS NOT NULL":
            return column.isnot(None)

        # Handle lack of value (shouldn't happen with frontend validation)
        if condition.value is None or condition.value == "":
            raise ValueError(f"Missing value for condition: {condition}")

        # Handle numeric comparisons for string columns that should be treated as numbers
        if condition.comparator in (">", "<", ">=", "<=") and column.type.__visit_name__.lower() == 'string':
            # Special handling for vs_result_value and lb_result_value
            if condition.column in ['vs_result_value', 'lb_result_value']:
                return self.build_numeric_comparison(column, condition.comparator, condition.value)

        # Handle case-insensitive equality operators for string columns
        if condition.comparator in ("=", "!=") and hasattr(column.type, 'python_type') and column.type.python_type == str:
            # For string columns, make the comparison case-insensitive
            if condition.comparator == "=":
                # Case-insensitive equality using LOWER()
                return func.lower(column) == func.lower(condition.value)
            elif condition.comparator == "!=":
                # Case-insensitive inequality using LOWER()
                return func.lower(column) != func.lower(condition.value)

        # Convert value to appropriate type for numeric columns
        converted_value = condition.value
        if condition.comparator in ("=", "!=", ">", "<", ">=", "<="):
            if isinstance(column.type, (Integer, BigInteger, Float)):
                converted_value = self.convert_value_to_column_type(column, condition.value)

        # Handle other comparisons based on comparator
        if condition.comparator == "=":
            # Special handling for boolean values
            if str(condition.value).lower() in ("true", "false"):
                bool_value = str(condition.value).lower() == "true"
                return column == bool_value
            return column == converted_value
        elif condition.comparator == "!=":
            return column != converted_value
        elif condition.comparator == ">":
            return column > converted_value
        elif condition.comparator == "<":
            return column < converted_value
        elif condition.comparator == ">=":
            return column >= converted_value
        elif condition.comparator == "<=":
            return column <= converted_value
        elif condition.comparator == "LIKE":
            return column.ilike(f"%{condition.value.lower()}%")
        elif condition.comparator == "IN":
            if not isinstance(condition.value, list):
                raise ValueError('condition.value should be an array of string.')
            
            return or_(*[column.ilike(f"%{item.lower()}%") for item in condition.value])

        elif condition.comparator == "NOT IN":
            if not isinstance(condition.value, list):
                raise ValueError('condition.value should be an array of strings.')
            
            # Return the positive condition - negation will be handled in build_where_condition
            # based on whether we're using EXISTS or NOT EXISTS
            return or_(*[column.ilike(f"%{item.lower()}%") for item in condition.value])
        elif condition.comparator in ("?", "?|", "?&", "@>", "<@"):
            # Handle JSONB operators
            # Convert value to appropriate format
            try:
                json_value = json.loads(condition.value)
                if isinstance(json_value, dict) or isinstance(json_value, list):
                    # Use SQLAlchemy text() for PostgreSQL JSONB operators
                    return text(f"{column.key} {condition.comparator} '{json.dumps(json_value)}'::jsonb")
            except (json.JSONDecodeError, AttributeError):
                # If not valid JSON, use as string
                return text(f"{column.key} {condition.comparator} '{condition.value}'::jsonb")

        raise ValueError(f"Unsupported comparator: {condition.comparator}")

    def build_where_condition(self, conditions: List[Tuple[int, QueryCondition]], operators: List[str]):
        """Build the where subquery based on the conditions and operators
            This method is not complete yet and the followings should be considered
            because this requires the followings
                - every condition should be the same table conditions
                - the condition shouldn't be for the main table - volunteers

            In other words, this doesn't join any table.
        """
        # NOTE: validation
        if len(conditions) < 1:
            raise Exception('empty conditions found.')

        # Get the table for these conditions
        # TODO: need to consider the case we place the volunteers table condition in the first place
        table = conditions[0][1].table
        model_class = self.__table_map.get(table)

        if not model_class:
            logger.warning(f'Invalid table found: {table}')
            # TODO: need to check what to return in this case.
            return None

        # Check if any condition uses a negative operator (like NOT IN)
        # If all conditions are negative and connected with AND, use NOT EXISTS
        all_negative = all(cond.is_negative_operator() for _, cond in conditions)
        
        # If we have a single negative condition, or all conditions are negative with AND operators
        use_not_exists = False
        if len(conditions) == 1 and conditions[0][1].is_negative_operator():
            use_not_exists = True
        elif all_negative and len(conditions) > 1:
            # Check if all operators between conditions are AND
            all_and = True
            for j in range(1, len(conditions)):
                idx1 = conditions[j-1][0]
                idx2 = conditions[j][0]
                for op_idx in range(idx1, idx2):
                    if op_idx < len(operators) and operators[op_idx].upper() == "OR":
                        all_and = False
                        break
                if not all_and:
                    break
            use_not_exists = all_and

        # Create a subquery for this bracket group
        subquery = select(1).select_from(model_class)

        # Add join conditions to main table
        join_conditions = []
        join_conditions.append(getattr(model_class, "volunteer_id") == MyVolunteers.id)
        if hasattr(model_class, "org_id"):
            join_conditions.append(getattr(model_class, "org_id") == MyVolunteers.org_id)
        if hasattr(model_class, "ehr"):
            join_conditions.append(getattr(model_class, "ehr") == MyVolunteers.ehr)

        subquery = subquery.where(and_(*join_conditions))

        condition_exprs = []
        for i, condition in conditions:
            expr = self.build_condition_expression(condition)
            # If using EXISTS (not NOT EXISTS) and condition is a negative operator,
            # we need to negate the expression
            if not use_not_exists and condition.is_negative_operator():
                expr = not_(expr)
            condition_exprs.append(expr)

        if len(condition_exprs) == 1:
            subquery = subquery.where(condition_exprs[0])
        else:
            # Apply operators in the correct order
            sub_query_where = condition_exprs[0]
            for j in range(1, len(condition_exprs)):
                idx1 = conditions[j-1][0]
                idx2 = conditions[j][0]

                # Find operator between these positions
                op = None
                for op_idx in range(idx1, idx2):
                    if op_idx < len(operators):
                        op = operators[op_idx]
                        break

                # Apply the operator
                if op == "OR":
                    sub_query_where = or_(sub_query_where, condition_exprs[j])
                else:  # Default to AND
                    sub_query_where = and_(sub_query_where, condition_exprs[j])

            subquery = subquery.where(sub_query_where)

        # Add LIMIT 1 for efficiency
        subquery = subquery.limit(1)
        
        # Return NOT EXISTS for negative conditions, EXISTS otherwise
        if use_not_exists:
            return ~exists(subquery)
        else:
            return exists(subquery)

    def build_query(self, query_params, org_ids=None):
        """
        Build a SQLAlchemy query using EXISTS clauses for bracketed conditions
        """
        if org_ids is None:
            org_ids = []

        # Parse query parameters
        conditions, operators, left_brackets, right_brackets = self.parse_query_params(query_params)

        # Start with a base query on MyVolunteers only (NO JOINS)
        query = select(MyVolunteers).where(MyVolunteers.org_id.in_(org_ids)) if org_ids else select(MyVolunteers)

        in_bracket = [False] * len(conditions)

        # Find bracket pairs - correctly matching left and right brackets
        bracket_pairs = []
        for left_idx in left_brackets:
            right_match = None
            min_right = float('inf')

            # Find the closest right bracket that's after this left bracket
            for right_idx in right_brackets:
                if right_idx >= left_idx and right_idx < min_right:
                    min_right = right_idx
                    right_match = right_idx

            if right_match is not None:
                bracket_conditions = []
                for idx_in_bracket in range(left_idx, right_match + 1):
                    in_bracket[idx_in_bracket] = True
                    bracket_conditions.append((idx_in_bracket, conditions[idx_in_bracket]))

                if bracket_conditions:
                    bracket_pairs.append(bracket_conditions)

        where_clauses = []
        # Handle main table conditions directly
        for i, condition in enumerate(conditions):
            # TODO: need to check if the main table condition is in any bracket pair and the operator
            if in_bracket[i]:
                continue

            if condition.table == "patschema.my_volunteers":
                expr = self.build_condition_expression(condition)
                where_clauses.append((i, expr))
            else:
                expr = self.build_where_condition([(i, condition)], operators)
                where_clauses.append((i, expr))

        # Process each bracket group
        for bracket_conditions in bracket_pairs:
            first_condition, *_ = bracket_conditions
            where_clauses.append((first_condition[0], self.build_where_condition(bracket_conditions, operators)))

        where_clauses.sort(key=lambda item: item[0])

        if not where_clauses:
            return query
        
        where_query = where_clauses[0][1]

        for first_idx, expr in where_clauses[1:]:

            if first_idx == 0:
                raise Exception('Unexpected case found! Check and correct this error.')

            if operators[first_idx - 1].lower() == 'or':
                where_query = or_(where_query, expr)
            else:
                where_query = and_(where_query, expr)

        return query.where(where_query)

    async def get_query_count(self, query_params: Dict[str, Any], session: AsyncSession, org_ids: List[str] = []) -> int:
        """
        Get the total number of records for a query without pagination

        Args:
            query_params: Dictionary of query parameters from frontend
            session: SQLAlchemy AsyncSession
            org_ids: List of organization IDs to filter by

        Returns:
            Total number of records
        """
        # Build the base query with the same conditions but count instead of fetching records
        base_query = self.build_query(query_params, org_ids=org_ids)
        count_query = select(func.count()).select_from(base_query.subquery())
        
        # Execute the count query asynchronously
        result = await session.execute(count_query)
        return result.scalar_one()

    def generate_sql(self, query_params: Dict[str, Any], org_ids: List[str] = []) -> str:
        """
        Generate SQL string from query parameters

        Args:
            query_params: Dictionary of query parameters from frontend
            org_ids: List of organization IDs to filter by

        Returns:
            SQL query string
        """
        query = self.build_query(query_params, org_ids=org_ids)
        return str(query.compile(compile_kwargs={"literal_binds": True}))

    async def execute_query(self, query_params: Dict[str, Any], session: AsyncSession, org_ids: List[str], page: int = 1, limit: int = 25) -> Tuple[List[Dict[str, Any]], int]:
        """
        Execute query and return results asynchronously

        Args:
            query_params: Dictionary of query parameters from frontend
            session: SQLAlchemy AsyncSession
            org_ids: List of organization IDs to filter by
            page: Page number for pagination (default: 1)
            limit: Number of records per page (default: 25)

        Returns:
            Tuple of (list of volunteer records as dictionaries, total count)
        """
        # Get total count asynchronously
        total_count = await self.get_query_count(query_params, session, org_ids)
        
        # Build the query with pagination
        query = self.build_query(query_params, org_ids=org_ids)

        if page < 1:
            page = 1

        if limit < 1:
            limit = 1

        query = query.offset((page - 1) * limit)
        query = query.limit(limit)

        # Execute the query asynchronously
        result = await session.execute(query)
        volunteers = result.scalars().all()

        # Convert to dictionaries
        return [volunteer.to_dict() for volunteer in volunteers], total_count
