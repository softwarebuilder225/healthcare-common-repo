from datetime import date, datetime

from sqlalchemy.orm import DeclarativeBase


class Base(DeclarativeBase):
    def as_dict(self):
        result = {}
        for c in self.__table__.columns:
            original_value = getattr(self, c.name)

            if isinstance(original_value, date):
                result[c.name] = original_value.strftime('%Y-%m-%d')
            elif isinstance(original_value, datetime):
                result[c.name] = original_value.strftime('%Y-%m-%d %H:%M:%S')
            else:
                result[c.name] = original_value

        return result
