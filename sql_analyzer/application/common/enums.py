from enum import StrEnum


class Lang(StrEnum):
    EN = 'en'
    RU = 'ru'


class NodeType(StrEnum):
    SEQ_SCAN = 'Seq Scan'
    PARALLEL_SEQ_SCAN = 'Parallel Seq Scan'
    AGGREGATE = 'Aggregate'
    HASH = 'Hash'
    HASH_JOIN = 'Hash Join'
    SORT = 'Sort'
    GROUP_AGGREGATE = 'GroupAggregate'
    HASH_AGGREGATE = 'HashAggregate'
    NESTED_LOOP = 'Nested Loop'
    BITMAP_HEAP_SCAN = 'Bitmap Heap Scan'
