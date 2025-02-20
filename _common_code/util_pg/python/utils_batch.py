import logging
from typing import List

from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy.dialects.postgresql import insert


logger = logging.getLogger(__name__)


async def insert_batch_to_table(session: AsyncSession, ModelClass, records: List[dict], batch_size: int = 1000, on_conflict_do_nothing: bool = False):
    for i in range(0, len(records), batch_size):
        batch = records[i:i + batch_size]

        stmt = insert(ModelClass).values(batch)

        if on_conflict_do_nothing:
            stmt = stmt.on_conflict_do_nothing()

        await session.execute(stmt)

    await session.commit()
    logger.debug(f'{len(records)} records inserted into {ModelClass.__table__.name}.')
