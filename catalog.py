"""Editorial fixtures. Historical figures are not live observations."""
HK1 = "https://www.hkma.gov.hk/eng/news-and-media/speeches/2023/12/20231205-1"
HK2 = "https://www.hkma.gov.hk/eng/news-and-media/press-releases/2024/02/20240207-6"
SG = "https://data.gov.sg/datasets/d_1b8dcef6bf32ece26deca60e59d99f71/view"
LICENCE = "https://data.gov.sg/open-data-licence"
DEMO = "https://example.org/fictional-solar"
AS_OF = "2026-12-20"
STAGES = ("Potential", "Exploring", "Pipeline", "Announced", "Tokenized", "Markets")
# Permission values express local editorial scope, not an external publication licence.
SOURCES = [
    dict(url=HK2,label="香港金管局 · 数字绿债发售公告",date="2024-02-07",rights="allowed",note="仅复核本地事实摘编，外发另审。"),
    dict(url=HK1,label="香港金管局 · 第二次发行筹备讲话",date="2023-12-05",rights="allowed",note="仅用于本地研究，不能证明实际发行金额。"),
    dict(url=SG,label="新加坡统计局 · 行业排放占比",date="2023",rights="allowed",note="显著署名并附开放许可。不得推断库存。"),
    dict(url=DEMO,label="内部虚构光伏算例（非外部来源）",date=AS_OF,rights="allowed",note="必须保留虚构标识，禁止进实盘。"),
    dict(url="https://verra.org/verra-website-terms-and-conditions-of-use/",label="Verra · 仅条款索引",date=AS_OF,rights="review",note="未获自动采集或 AI 处理许可，暂停。")
]
ASSETS=[
    dict(id="RW-HK24",name="香港第二次数字绿债",stage="Tokenized",category="绿色金融 · 数字债券",fictional=False,
         summary="发行公告记录约 60 亿港元等值的历史发售规模。未核链上余额和二级市场行情。",
         evidence=[dict(date="2023-12-05",label="筹备讲话提到第二次代币化发行，未公布最终金额。",url=HK1),
                   dict(date="2024-02-07",label="政府公布成功发售两年期数字绿债，四个计价币种。",url=HK2)],
         missing=["当前存续与到期偿付凭据","可验证的链上供应量","二级市场成交时间与场所"]),
    dict(id="RW-SOLAR",name="光伏电站售电应收款",stage="Potential",category="能源 · 应收账款",fictional=True,
         summary="虚构研究假设。未收到任何项目方的真实发行计划。",evidence=[],missing=["购电合同与买方义务","转让限制和授权","回款记录与成本证据"])
]
ARTICLES=[
    dict(id="CD-HK24",asset_id="RW-HK24",stage="Tokenized",title="一笔数字绿债，从筹备到发行",category="项目观察",source=HK2,
         summary="两份相隔两个月的官方记录，说明一个项目何时可以从筹备转为已发行。",
         body="""2024 年 2 月 7 日，香港特区政府公布成功发售约 60 亿港元等值的两年期数字绿色债券。

2023 年 12 月 5 日，香港金管局在讲话中已提到第二次代币化发行正在筹备。当时只能记录项目进展，最终金额仍待发行公告。

发售公告将债券分为港元、人民币、美元及欧元四部分。记录折算后的总额一次，避免把四个币种的面额直接相加或重复统计。

这笔数字属于历史发行记录。后续若要研究流动性，仍需核实存续状态、交易场所、转让限制和实际成交。"""),
    dict(id="CD-SG23",asset_id="",stage="",title="排放占比高，意味着可卖的碳信用多吗？",category="数据图解",source=SG,
         summary="新加坡 2023 年直接排放数据里，工业和电力相差 8.6 个百分点。这能说明什么？",
         body="""2023 年，新加坡工业的直接排放占比为 47.3%，电力为 38.7%，交通运输为 11.7%。这里节选三个行业，不能将直接排放与另一口径的间接排放相加。

国家统计描述排放结构。判断项目能否交付，要另查登记编号、签发、注销、持有人与转让授权。本文不关联单个项目。

数据来自新加坡统计局 Greenhouse Gas Emissions By Sector, Annual，取自 data.gov.sg（2026-12-20）。中文节选。Singapore Open Data Licence v1.0 · """+LICENCE),
    dict(id="CD-SOLAR",asset_id="RW-SOLAR",stage="Potential",title="光伏电站的售电收入，能支持代币化吗？",category="深度解读",source=DEMO,
         summary="虚构项目。用购电合同的假设场景，检验新增收益能否覆盖成本。",
         body="""虚构算例。假设电站按月卖电，先分清电站所有权、未来收入预期与合同项下已经形成的应收款，再查付款义务、转让限制和历史回款。

比较同一币种和期间内的两种方案。年度新增收益或节约成本，扣除新增运营开支后才是每年净改善。净改善不为正时，一次性投入没有静态回收来源。

测算不考虑时间价值、税费和违约风险。改变输入只用于研究，不会修改资产金额或发行阶段。""")
]
