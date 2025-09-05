from typing import Any

from sql_analyzer.application.common.enums import Lang, NodeType
from sql_analyzer.application.interfaces.recommendations.generator import IRecommendationsGenerator


class RecommendationsGenerator(IRecommendationsGenerator):
    __slots__ = ()

    def generate(self, plan: dict[str, Any], *, lang: Lang = Lang.EN) -> dict[str, list[str] | str]:
        result = {}
        result['recommendations'] = self.recommendations_from_plan(plan, lang=lang)
        result['score'] = self._calculate_performance_score(plan)
        return result

    def _flatten_plans(self, plan_node: dict[str, Any]) -> list[dict[str, Any]]:
        nodes: list[dict[str, Any]] = [plan_node]
        for child in plan_node.get('Plans', []):
            nodes.extend(self._flatten_plans(child))
        return nodes

    def _t(self, key: str, lang: Lang, **kwargs: Any) -> str:
        messages: dict[str, dict[Lang, str]] = {
            'seq_scan_large': {
                Lang.EN: "Consider adding/selective indexes or filters: {node_type} on '{rel_name}' with {plan_rows} rows.",
                Lang.RU: "Рассмотрите добавление избирательных индексов или фильтров: {node_type} по таблице '{rel_name}', обработано {plan_rows} строк.",
            },
            'high_mem': {
                Lang.EN: 'High memory usage in {node_type} (peak {peak_kb}kB). Consider increasing work_mem or reducing input cardinality.',
                Lang.RU: 'Высокое потребление памяти в {node_type} (пик {peak_kb}kB). Рассмотрите увеличение work_mem или уменьшение кардинальности входных данных.',
            },
            'hash_join_large': {
                Lang.EN: 'Hash Join on large inputs ({plan_rows} rows). Ensure join keys are indexed or reduce join size earlier.',
                Lang.RU: 'Hash Join на больших входах ({plan_rows} строк). Убедитесь, что ключи соединения индексированы, либо уменьшите размер соединения раньше.',
            },
            'expensive_sort': {
                Lang.EN: 'Expensive Sort over {plan_rows} rows. Consider index on ({keys}) to avoid runtime sort.',
                Lang.RU: 'Дорогостоящая сортировка по {plan_rows} строкам. Рассмотрите индекс по ({keys}) для избежания сортировки во время выполнения.',
            },
            'multiple_seq_scans': {
                Lang.EN: "Multiple sequential scans on '{rel}'. Consider indexing, filtering earlier, or materializing intermediate results.",
                Lang.RU: "Множественные последовательные сканирования таблицы '{rel}'. Рассмотрите индексацию, раннюю фильтрацию или материализацию промежуточных результатов.",
            },
            'predicate_indexing': {
                Lang.EN: 'Filter includes date/status fields. Ensure indexes exist on these predicate columns.',
                Lang.RU: 'Фильтр содержит поля даты/статуса. Убедитесь, что на этих столбцах-предикатах есть индексы.',
            },
            'performance_score': {
                Lang.EN: 'Performance score: {score}/100',
                Lang.RU: 'Оценка производительности: {score}/100',
            },
            'wide_row_sort': {
                Lang.EN: 'Sorting very wide rows ({plan_width} bytes). Consider reducing number of columns in SELECT or creating covering index.',
                Lang.RU: 'Сортировка очень широких строк ({plan_width} байт). Рассмотрите уменьшение количества столбцов в SELECT или создание покрывающего индекса.',
            },
            'nested_loop_large': {
                Lang.EN: 'Nested Loop join on large dataset ({plan_rows} rows). Consider using Hash Join or adding indexes.',
                Lang.RU: 'Nested Loop соединение на большом наборе данных ({plan_rows} строк). Рассмотрите использование Hash Join или добавление индексов.',
            },
            'many_joins': {
                Lang.EN: 'Query has many joins ({join_count}). Consider simplifying query or using materialized views.',
                Lang.RU: 'Запрос имеет много соединений ({join_count}). Рассмотрите упрощение запроса или использование материализованных представлений.',
            },
            'aggregate_without_index': {
                Lang.EN: 'Aggregation without proper index on group by columns: {group_keys}.',
                Lang.RU: 'Агрегация без подходящего индекса по столбцам группировки: {group_keys}.',
            },
            'bitmap_heap_scan': {
                Lang.EN: 'Bitmap Heap Scan used. Ensure statistics are up to date for optimal bitmap index usage.',
                Lang.RU: 'Используется Bitmap Heap Scan. Убедитесь, что статистика актуальна для оптимального использования bitmap индексов.',
            },
        }
        template = messages.get(key, {}).get(lang) or messages.get(key, {}).get(Lang.EN) or ''
        return template.format(**kwargs)

    def _calculate_performance_score(self, plan: dict[str, Any]) -> int:
        """Calculate performance score based on execution plan analysis"""
        root = plan.get('Plan') or {}
        all_nodes = self._flatten_plans(root) if root else []

        if not all_nodes:
            return 100

        # Initialize penalty counters
        penalties = 0
        max_penalties = 0

        # Check for sequential scans
        for node in all_nodes:
            node_type = node.get('Node Type')
            actual_rows = node.get('Actual Rows', 0)
            plan_rows = node.get('Plan Rows', 0)
            peak_mem = node.get('Peak Memory Usage', 0)
            plan_width = node.get('Plan Width', 0)

            if node_type in (NodeType.SEQ_SCAN, NodeType.PARALLEL_SEQ_SCAN):
                max_penalties += 10
                if plan_rows > 10000:
                    penalties += 10
                elif plan_rows > 5000:
                    penalties += 5

            if node_type in (
                NodeType.AGGREGATE,
                NodeType.HASH,
                NodeType.HASH_JOIN,
                NodeType.SORT,
                NodeType.GROUP_AGGREGATE,
                NodeType.HASH_AGGREGATE,
            ):
                max_penalties += 10
                if peak_mem > 1024:
                    penalties += 10
                elif peak_mem > 512:
                    penalties += 5

            if node_type == NodeType.HASH_JOIN:
                max_penalties += 10
                if plan_rows > 10000:
                    penalties += 10
                elif plan_rows > 5000:
                    penalties += 5

            elif node_type == NodeType.SORT:
                max_penalties += 20
                if plan_rows > 10000:
                    penalties += 10
                elif plan_rows > 5000:
                    penalties += 5

                # Additional penalty for wide rows
                if plan_width > 1000:
                    penalties += 10
                elif plan_width > 500:
                    penalties += 5

            elif node_type == NodeType.NESTED_LOOP:
                max_penalties += 10
                if actual_rows > 5000:
                    penalties += 10
                elif actual_rows > 1000:
                    penalties += 5

        # Calculate score (0-100 scale)
        if max_penalties == 0:
            return 100

        score = max(0, 100 - (penalties / max_penalties) * 100)
        return round(score)

    def recommendations_from_plan(self, plan: dict[str, Any], *, lang: Lang = Lang.EN) -> list[str]:
        recs: list[str] = []
        root = plan.get('Plan') or {}
        all_nodes = self._flatten_plans(root) if root else []

        # Aggregate recommendations from specialized generators
        recs.extend(self._recs_for_seq_scans(all_nodes, lang))
        recs.extend(self._recs_for_high_mem_ops(all_nodes, lang))
        recs.extend(self._recs_for_hash_joins(all_nodes, lang))
        recs.extend(self._recs_for_sorts(all_nodes, lang))
        recs.extend(self._recs_for_multiple_seq_scans(all_nodes, lang))
        recs.extend(self._recs_for_predicate_indexing(all_nodes, lang))
        recs.extend(self._recs_for_wide_row_sorts(all_nodes, lang))
        recs.extend(self._recs_for_nested_loops(all_nodes, lang))
        recs.extend(self._recs_for_many_joins(all_nodes, lang))
        recs.extend(self._recs_for_aggregates(all_nodes, lang))
        recs.extend(self._recs_for_bitmap_scans(all_nodes, lang))

        # De-duplicate while preserving order
        seen: set[str] = set()
        uniq_recs: list[str] = []
        for r in recs:
            if r not in seen:
                uniq_recs.append(r)
                seen.add(r)
        return uniq_recs

    def _recs_for_seq_scans(self, all_nodes: list[dict[str, Any]], lang: Lang) -> list[str]:
        recs: list[str] = []
        for node in all_nodes:
            node_type = node.get('Node Type')
            rel_name = node.get('Relation Name') or node.get('Alias')
            plan_rows = node.get('Plan Rows') or 0
            if (
                node_type in (NodeType.SEQ_SCAN, NodeType.PARALLEL_SEQ_SCAN)
                and rel_name
                and plan_rows
                and plan_rows > 10000
            ):
                recs.append(
                    self._t('seq_scan_large', lang, node_type=node_type, rel_name=rel_name, plan_rows=plan_rows)
                )
        return recs

    def _recs_for_high_mem_ops(self, all_nodes: list[dict[str, Any]], lang: Lang) -> list[str]:
        recs: list[str] = []
        for node in all_nodes:
            node_type = node.get('Node Type')
            peak_mem = node.get('Peak Memory Usage') or 0
            if node_type in (
                NodeType.AGGREGATE,
                NodeType.HASH,
                NodeType.HASH_JOIN,
                NodeType.SORT,
                NodeType.GROUP_AGGREGATE,
                NodeType.HASH_AGGREGATE,
            ):
                if peak_mem and isinstance(peak_mem, (int, float)) and peak_mem > 512:
                    recs.append(self._t('high_mem', lang, node_type=node_type, peak_kb=int(peak_mem)))
        return recs

    def _recs_for_hash_joins(self, all_nodes: list[dict[str, Any]], lang: Lang) -> list[str]:
        recs: list[str] = []
        for node in all_nodes:
            if node.get('Node Type') == NodeType.HASH_JOIN:
                inner_unique = node.get('Inner Unique')
                plan_rows = node.get('Plan Rows') or 0
                if not inner_unique and plan_rows and plan_rows > 5000:
                    recs.append(self._t('hash_join_large', lang, plan_rows=plan_rows))
        return recs

    def _recs_for_sorts(self, all_nodes: list[dict[str, Any]], lang: Lang) -> list[str]:
        recs: list[str] = []
        for node in all_nodes:
            if node.get('Node Type') == NodeType.SORT:
                plan_rows = node.get('Plan Rows') or 0
                sort_keys = node.get('Sort Key')
                if plan_rows and plan_rows > 5000 and sort_keys:
                    recs.append(self._t('expensive_sort', lang, plan_rows=plan_rows, keys=', '.join(sort_keys)))
        return recs

    def _recs_for_multiple_seq_scans(self, all_nodes: list[dict[str, Any]], lang: Lang) -> list[str]:
        recs: list[str] = []
        rel_scan_counts: dict[str, int] = {}
        for node in all_nodes:
            if node.get('Node Type') in (NodeType.SEQ_SCAN, NodeType.PARALLEL_SEQ_SCAN):
                rel = node.get('Relation Name') or node.get('Alias')
                if rel:
                    rel_scan_counts[rel] = rel_scan_counts.get(rel, 0) + 1
        for rel, count in rel_scan_counts.items():
            if count >= 2:
                recs.append(self._t('multiple_seq_scans', lang, rel=rel))
        return recs

    def _recs_for_predicate_indexing(self, all_nodes: list[dict[str, Any]], lang: Lang) -> list[str]:
        recs: list[str] = []
        for node in all_nodes:
            filter_text = node.get('Filter')
            if filter_text and any(tok in str(filter_text) for tok in ('date', 'status', 'created_at', 'updated_at')):
                recs.append(self._t('predicate_indexing', lang))
        return recs

    def _recs_for_wide_row_sorts(self, all_nodes: list[dict[str, Any]], lang: Lang) -> list[str]:
        recs: list[str] = []
        for node in all_nodes:
            if node.get('Node Type') == NodeType.SORT:
                plan_width = node.get('Plan Width', 0)
                if plan_width > 1000:
                    recs.append(self._t('wide_row_sort', lang, plan_width=plan_width))
        return recs

    def _recs_for_nested_loops(self, all_nodes: list[dict[str, Any]], lang: Lang) -> list[str]:
        recs: list[str] = []
        for node in all_nodes:
            if node.get('Node Type') == NodeType.NESTED_LOOP:
                plan_rows = node.get('Plan Rows', 0)
                if plan_rows > 5000:
                    recs.append(self._t('nested_loop_large', lang, plan_rows=plan_rows))
        return recs

    def _recs_for_many_joins(self, all_nodes: list[dict[str, Any]], lang: Lang) -> list[str]:
        recs: list[str] = []
        join_count = sum(1 for node in all_nodes if 'Join' in node.get('Node Type', ''))
        if join_count > 5:
            recs.append(self._t('many_joins', lang, join_count=join_count))
        return recs

    def _recs_for_aggregates(self, all_nodes: list[dict[str, Any]], lang: Lang) -> list[str]:
        recs: list[str] = []
        for node in all_nodes:
            if node.get('Node Type') == NodeType.AGGREGATE:
                group_keys = node.get('Group Key')
                if group_keys:
                    # Check if aggregation is done on a seq scan (suggests missing index)
                    has_seq_scan_child = any(
                        child.get('Node Type') in (NodeType.SEQ_SCAN, NodeType.PARALLEL_SEQ_SCAN)
                        for child in node.get('Plans', [])
                    )
                    if has_seq_scan_child:
                        recs.append(self._t('aggregate_without_index', lang, group_keys=', '.join(group_keys)))
        return recs

    def _recs_for_bitmap_scans(self, all_nodes: list[dict[str, Any]], lang: Lang) -> list[str]:
        recs: list[str] = []
        for node in all_nodes:
            if node.get('Node Type') == NodeType.BITMAP_HEAP_SCAN:
                recs.append(self._t('bitmap_heap_scan', lang))
        return recs
