"""虚构制度的可核验范围。未登记的城市不自动套用其他城市。"""

from .config import ROOT

POLICY = "差旅报销制度.md"
CITIES = ("北京", "上海", "广州", "深圳", "南京", "杭州", "成都", "苏州", "武汉")
ROLES = ("普通员工", "部门负责人")
CLAUSES = (
    "一线城市（北京、上海、广州、深圳）：普通员工每晚不超过 500 元，部门负责人不超过 700 元。",
    "其他城市：普通员工每晚不超过 350 元，部门负责人不超过 500 元。",
)


def limit(city, role, text=None):
    if city not in CITIES or role not in ROLES:
        raise ValueError("请确认城市和职级，未登记的城市需人工核对")
    if text is None:
        text = (ROOT / "sample_docs" / POLICY).read_text(encoding="utf8")
    tier = int(city not in CITIES[:4])
    if CLAUSES[tier] not in text:
        raise ValueError("制度条款已变动或不完整，请复核")
    return ((500, 700), (350, 500))[tier][ROLES.index(role)], CLAUSES[tier]
