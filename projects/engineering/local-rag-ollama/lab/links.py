"""从历史记录映射字段，保留上游记录 ID。"""

SOURCES = {
    "quality": ["support", "analytics", "qa", "knowledge"],
    "personal": ["meeting", "support"],
}


def import_rows(target, rows):
    fields = {}
    tasks = []
    batches = set()
    for row in rows:
        kind = row["scenario"]
        data = row["input"]
        out = row["output"]
        if kind not in SOURCES[target] or row["status"] != "review":
            raise ValueError("请选择有结果的上游任务")
        if target == "quality":
            if "批次" in data:
                batches.add(data["批次"])
            if kind == "support":
                fields.update(data)
            if kind == "analytics":
                fields["事件"] = data["事件"]
            if kind == "qa":
                fields["日志"] = "\n".join(
                    f"{data['批次']} {data['需求编号']} {line}"
                    for item in out["facts"]["failed"]
                    for line in item.splitlines()
                )
            if kind == "knowledge":
                fields["参考资料"] = out["draft"]
        elif kind == "meeting":
            tasks.extend(
                "|".join(x or "" for x in task) for task in out["facts"]["tasks"]
            )
        else:
            tasks.append(f"工单|{data['工单']}|1|跟进{data['现象']}|")
    if len(batches) > 1:
        raise ValueError("不同批次不可合并")
    if batches:
        fields["批次"] = batches.pop()
    if tasks:
        fields["行动项"] = "\n".join(tasks)
    return fields
