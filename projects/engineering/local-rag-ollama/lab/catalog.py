"""表单字段与可编辑的虚构样例。"""

TITLES = {
    "knowledge": "知识问答",
    "qa": "研发与测试",
    "sales": "销售与售前",
    "support": "客服与工单",
    "meeting": "文档与会议",
    "analytics": "数据分析",
    "expense": "人力行政财务",
    "quality": "质量与售后",
    "personal": "个人效率",
}
EVENTS = "batch,device,event\nB17,A01,offline\nB17,A01,offline\nB17,A02,offline"
TICKET = {"工单": "T17", "批次": "B17", "现象": "固件升级后设备离线"}
SAMPLES = {
    "knowledge": {"问题": "普通员工在上海出差每晚住宿限额是多少？"},
    "qa": {
        "需求编号": "R17",
        "批次": "B17",
        "JUnit": '<testsuite><testcase name="test_reconnect"><failure message="重连超时">设备 A01 等待超时</failure></testcase></testsuite>',
    },
    "sales": {"需求": "Ka 频段\n手机直连卫星\n防水等级"},
    "support": TICKET.copy(),
    "meeting": {
        "会议编号": "M17",
        "纪要": "待办：复验设备｜林工｜2027-01-04\n待办：汇总结果｜陈工｜",
    },
    "analytics": {"批次": "B17", "事件": EVENTS},
    "expense": {"城市": "上海", "职级": "普通员工", "逐夜金额": "600,400"},
    "quality": {**TICKET, "事件": EVENTS, "日志": "B17 R17 test_reconnect 重连超时"},
    "personal": {
        "行动项": "会议|M17|1|复验设备|2027-01-04\n工单|T17|1|回访客户|2027-01-05"
    },
}
HINTS = {
    "JUnit": "粘贴 JUnit XML",
    "事件": "CSV 表头 batch,device,event，离线事件填 offline",
    "行动项": "每行 来源类型|来源编号|行动编号|标题|可选日期 YYYY-MM-DD",
    "纪要": "每行 待办：任务｜负责人｜日期，未知字段留空",
    "需求": "每行一个规格关键词",
    "逐夜金额": "按晚填写，用逗号分隔，单位为元",
    "日志": "每行以批次编号开头",
}
