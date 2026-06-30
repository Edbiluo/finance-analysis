# A股量化交易完整业务规则体系

---

## 1. 多因子智能选股体系

### 1.1 基本面因子（权重40分）

| 因子名称 | 计算方法 | 筛选阈值 | 权重 |
|---------|---------|---------|------|
| ROE（扣非） | 归母净利润(扣非) / 平均净资产 × 100% | ≥15% 得满分，10-15% 得60%，<10% 得0分 | 10分 |
| 净利润增速 | (本期净利润 - 上期净利润) / |上期净利润| × 100% | ≥30% 得满分，15-30% 得60%，0-15% 得30%，<0% 得0分 | 8分 |
| 营收增速 | (本期营收 - 上期营收) / 上期营收 × 100% | ≥20% 得满分，10-20% 得60%，<10% 得0分 | 6分 |
| 毛利率 | (营收 - 营业成本) / 营收 × 100% | ≥40% 得满分，25-40% 得60%，<25% 得30% | 5分 |
| 资产负债率 | 总负债 / 总资产 × 100% | <50% 得满分，50-65% 得60%，>65% 得0分（金融业除外） | 4分 |
| 经营现金流/净利润 | 经营活动产生的现金流量净额 / 净利润 | ≥1.0 得满分，0.7-1.0 得60%，<0.7 得0分 | 4分 |
| PE分位 | 当前PE在近5年PE中的百分位 | <30% 得满分，30-50% 得60%，50-70% 得30%，>70% 得0分 | 3分 |

```pseudo
function calc_fundamental_score(stock):
    score = 0
    roe = get_roe_deducted(stock)
    if roe >= 15: score += 10
    elif roe >= 10: score += 6
    else: score += 0

    profit_growth = get_net_profit_growth(stock)
    if profit_growth >= 30: score += 8
    elif profit_growth >= 15: score += 4.8
    elif profit_growth >= 0: score += 2.4
    else: score += 0

    revenue_growth = get_revenue_growth(stock)
    if revenue_growth >= 20: score += 6
    elif revenue_growth >= 10: score += 3.6
    else: score += 0

    gross_margin = get_gross_margin(stock)
    if gross_margin >= 40: score += 5
    elif gross_margin >= 25: score += 3
    else: score += 1.5

    debt_ratio = get_debt_ratio(stock)
    if debt_ratio < 50: score += 4
    elif debt_ratio < 65: score += 2.4
    else: score += 0

    cf_ratio = get_operating_cf(stock) / get_net_profit(stock)
    if cf_ratio >= 1.0: score += 4
    elif cf_ratio >= 0.7: score += 2.4
    else: score += 0

    pe_percentile = get_pe_percentile_5y(stock)
    if pe_percentile < 30: score += 3
    elif pe_percentile < 50: score += 1.8
    elif pe_percentile < 70: score += 0.9
    else: score += 0

    return score  # 满分40
```

### 1.2 技术面因子（权重30分）

| 因子名称 | 计算方法 | 买入条件 | 权重 |
|---------|---------|---------|------|
| 均线多头排列 | MA5 > MA10 > MA20 > MA60 | 四线多头排列得满分，三线多头得60% | 8分 |
| MACD金叉 | DIF上穿DEA | 零轴上方金叉得满分，零轴下方金叉得50% | 6分 |
| 量价配合 | 当日成交量/MA20成交量 | 放量突破(量比1.5-3.0)得满分，温和放量(1.2-1.5)得60% | 6分 |
| RSI位置 | RSI(14) | 40-60区间向上得满分，60-70得60%，>70或<30得0分 | 4分 |
| 突破形态 | 收盘价突破近N日高点 | 突破20日高点得满分，突破10日高点得60% | 4分 |
| 布林带位置 | (收盘价-中轨)/(上轨-中轨) | 中轨至上轨之间(0.3-0.7)得满分 | 2分 |

```pseudo
function calc_technical_score(stock):
    score = 0
    ma5, ma10, ma20, ma60 = get_ma(stock, [5,10,20,60])

    # 均线多头排列
    if ma5 > ma10 > ma20 > ma60: score += 8
    elif ma5 > ma10 > ma20: score += 4.8
    elif ma5 > ma10: score += 2.4
    else: score += 0

    # MACD金叉
    dif, dea, macd_hist = get_macd(stock)
    if dif > dea and dif > 0: score += 6       # 零轴上方金叉
    elif dif > dea and dif <= 0: score += 3    # 零轴下方金叉
    else: score += 0

    # 量价配合
    vol_ratio = get_volume(stock) / get_ma_volume(stock, 20)
    if 1.5 <= vol_ratio <= 3.0: score += 6
    elif 1.2 <= vol_ratio < 1.5: score += 3.6
    elif vol_ratio > 3.0: score += 2  # 过度放量扣分
    else: score += 0

    # RSI
    rsi = get_rsi(stock, 14)
    if 40 <= rsi <= 60: score += 4
    elif 60 < rsi <= 70: score += 2.4
    else: score += 0

    # 突破形态
    close = get_close(stock)
    high_20 = get_highest(stock, 20)
    high_10 = get_highest(stock, 10)
    if close > high_20: score += 4
    elif close > high_10: score += 2.4
    else: score += 0

    # 布林带
    upper, mid, lower = get_bollinger(stock, 20, 2)
    boll_pos = (close - mid) / (upper - mid) if upper != mid else 0
    if 0.3 <= boll_pos <= 0.7: score += 2
    elif 0 <= boll_pos < 0.3: score += 1
    else: score += 0

    return score  # 满分30
```

### 1.3 资金情绪因子（权重30分）

| 因子名称 | 数据来源 | 判断标准 | 权重 |
|---------|---------|---------|------|
| 主力资金净流入 | Level2逐笔成交(大单≥50万股或≥100万元) | 连续3日净流入得满分，1-2日得60% | 8分 |
| 北向资金持仓变化 | 沪深港通每日持股数据 | 近5日增仓≥10%得满分，5-10%得60% | 6分 |
| 龙虎榜机构买入 | 交易所龙虎榜数据 | 近10日有机构席位净买入得满分 | 5分 |
| 融资余额变化 | 两融数据 | 近5日融资净买入额占流通市值>0.5%得满分 | 4分 |
| 大宗交易溢价 | 大宗交易数据 | 近5日有溢价大宗交易得满分，折价<5%得60% | 3分 |
| 筹码集中度 | 股东户数变化(季报) | 户数环比减少≥5%得满分，减少1-5%得60% | 4分 |

```pseudo
function calc_sentiment_score(stock):
    score = 0

    # 主力资金
    main_flow_days = count_consecutive_main_inflow(stock, threshold=1000000)
    if main_flow_days >= 3: score += 8
    elif main_flow_days >= 1: score += 4.8
    else: score += 0

    # 北向资金
    north_change = get_north_holding_change(stock, 5)  # 5日持仓变化百分比
    if north_change >= 10: score += 6
    elif north_change >= 5: score += 3.6
    else: score += 0

    # 龙虎榜
    inst_net_buy = get_dragon_tiger_inst_buy(stock, 10)  # 近10日机构净买入金额
    if inst_net_buy > 0: score += 5
    else: score += 0

    # 融资余额
    margin_change_ratio = get_margin_buy_change(stock, 5) / get_float_market_cap(stock)
    if margin_change_ratio > 0.005: score += 4
    elif margin_change_ratio > 0.002: score += 2.4
    else: score += 0

    # 大宗交易
    block_trade = get_block_trade_premium(stock, 5)  # 近5日大宗交易溢价率
    if block_trade > 0: score += 3
    elif block_trade > -0.05: score += 1.8
    else: score += 0

    # 筹码集中度
    holder_change = get_holder_count_change(stock)  # 最新季度股东户数环比变化
    if holder_change <= -5: score += 4
    elif holder_change <= -1: score += 2.4
    else: score += 0

    return score  # 满分30
```

### 1.4 综合打分排名输出标准

```pseudo
function rank_stocks(stock_pool):
    results = []
    for stock in stock_pool:
        fundamental = calc_fundamental_score(stock)    # 0-40
        technical = calc_technical_score(stock)         # 0-30
        sentiment = calc_sentiment_score(stock)         # 0-30
        total = fundamental + technical + sentiment     # 0-100

        results.append({
            'code': stock.code,
            'name': stock.name,
            'total_score': total,
            'fundamental_score': fundamental,
            'technical_score': technical,
            'sentiment_score': sentiment,
            'rank_level': classify_rank(total)
        })

    results.sort(key=lambda x: x['total_score'], reverse=True)
    return results[:20]  # 输出前20名

function classify_rank(score):
    if score >= 80: return "强烈推荐"
    elif score >= 65: return "推荐"
    elif score >= 50: return "观望"
    else: return "回避"
```

---

## 2. 标准化个股基本面分析清单

### 2.1 排雷指标

| 指标 | 安全 | 警告 | 危险 | 计算方法 |
|------|------|------|------|---------|
| 商誉占净资产比 | <10% | 10-30% | >30% | 商誉 / 归母净资产 × 100% |
| 大股东质押比例 | <20% | 20-50% | >50% | 大股东已质押股份 / 大股东持股总数 × 100% |
| 应收账款/营收 | <20% | 20-40% | >40% | 应收账款 / 营业收入 × 100% |
| 应收增速-营收增速 | <5% | 5-20% | >20% | 应收账款增速 - 营收增速 |
| 存货周转天数变化 | 同比减少或不变 | 同比增加1-30天 | 同比增加>30天 | (期初存货+期末存货)/2 / 营业成本 × 365 |
| 关联交易占营收比 | <10% | 10-30% | >30% | 关联交易总额 / 营业收入 × 100% |
| 审计意见 | 标准无保留 | 带强调事项段 | 保留/否定/无法表示 | 年报审计意见类型 |
| 频繁更换会计师事务所 | 3年内未更换 | 3年内更换1次 | 2年内更换≥2次 | 近3年审计机构变更次数 |

```pseudo
function check_mines(stock):
    alerts = []

    goodwill_ratio = get_goodwill(stock) / get_net_equity(stock) * 100
    if goodwill_ratio > 30:
        alerts.append({"item": "商誉占比", "level": "危险", "value": goodwill_ratio})
    elif goodwill_ratio > 10:
        alerts.append({"item": "商誉占比", "level": "警告", "value": goodwill_ratio})
    else:
        alerts.append({"item": "商誉占比", "level": "安全", "value": goodwill_ratio})

    pledge_ratio = get_major_holder_pledge_ratio(stock)
    if pledge_ratio > 50:
        alerts.append({"item": "大股东质押", "level": "危险", "value": pledge_ratio})
    elif pledge_ratio > 20:
        alerts.append({"item": "大股东质押", "level": "警告", "value": pledge_ratio})
    else:
        alerts.append({"item": "大股东质押", "level": "安全", "value": pledge_ratio})

    ar_ratio = get_accounts_receivable(stock) / get_revenue(stock) * 100
    if ar_ratio > 40:
        alerts.append({"item": "应收账款/营收", "level": "危险", "value": ar_ratio})
    elif ar_ratio > 20:
        alerts.append({"item": "应收账款/营收", "level": "警告", "value": ar_ratio})
    else:
        alerts.append({"item": "应收账款/营收", "level": "安全", "value": ar_ratio})

    # 存在任一"危险"项则整体判定为"不可买入"
    danger_count = sum(1 for a in alerts if a["level"] == "危险")
    warning_count = sum(1 for a in alerts if a["level"] == "警告")

    if danger_count >= 1: overall = "禁止买入"
    elif warning_count >= 3: overall = "高风险-谨慎"
    elif warning_count >= 1: overall = "中等风险-关注"
    else: overall = "基本面健康"

    return alerts, overall
```

### 2.2 盈利指标

| 指标 | 安全 | 警告 | 危险 |
|------|------|------|------|
| ROE(扣非,TTM) | ≥15% | 8-15% | <8% |
| 净利润增速(YoY) | ≥20% | 0-20% | <0% |
| 扣非净利润增速 | ≥15% | 0-15% | <0% |
| 毛利率 | ≥30% | 15-30% | <15% |
| 净利率 | ≥10% | 5-10% | <5% |
| 连续盈利年数 | ≥5年 | 3-5年 | <3年 |

### 2.3 现金流指标

| 指标 | 安全 | 警告 | 危险 |
|------|------|------|------|
| 经营现金流/净利润 | ≥1.0 | 0.5-1.0 | <0.5 |
| 自由现金流 | >0且连续3年为正 | >0但不连续 | <0 |
| 现金流增速 vs 利润增速 | 现金流增速≥利润增速 | 差值在-20%以内 | 差值>-20% |
| 货币资金/短期负债 | ≥1.5 | 1.0-1.5 | <1.0 |

### 2.4 估值指标

| 指标 | 安全 | 警告 | 危险 |
|------|------|------|------|
| PE/行业均值PE | <0.8 | 0.8-1.2 | >1.2 |
| PB/行业均值PB | <0.8 | 0.8-1.5 | >1.5 |
| PEG | <0.8 | 0.8-1.5 | >1.5 |
| PE历史分位(5年) | <30% | 30-70% | >70% |
| PS(市销率)对比行业 | <行业均值 | 1-1.5倍行业均值 | >1.5倍行业均值 |

```pseudo
function calc_valuation_assessment(stock):
    industry = get_industry(stock)
    pe = get_pe_ttm(stock)
    pb = get_pb(stock)
    industry_pe = get_industry_avg_pe(industry)
    industry_pb = get_industry_avg_pb(industry)

    pe_ratio = pe / industry_pe if industry_pe > 0 else 999
    pb_ratio = pb / industry_pb if industry_pb > 0 else 999
    peg = pe / (get_net_profit_growth(stock)) if get_net_profit_growth(stock) > 0 else 999

    result = {}
    result['pe_vs_industry'] = "安全" if pe_ratio < 0.8 else ("警告" if pe_ratio < 1.2 else "危险")
    result['pb_vs_industry'] = "安全" if pb_ratio < 0.8 else ("警告" if pb_ratio < 1.5 else "危险")
    result['peg'] = "安全" if peg < 0.8 else ("警告" if peg < 1.5 else "危险")

    return result
```

---

## 3. 技术面买卖信号判定规则

### 3.1 均线系统信号

| 信号名称 | 触发条件 | 信号强度 |
|---------|---------|---------|
| 短期金叉(看多) | MA5上穿MA10，且MA20方向向上(MA20今日值>5日前值) | 弱买入信号(+1) |
| 中期金叉(看多) | MA10上穿MA20，且MA60方向向上 | 中买入信号(+2) |
| 强势多头排列 | MA5>MA10>MA20>MA60，且收盘价站上MA5 | 强买入信号(+3) |
| 短期死叉(看空) | MA5下穿MA10 | 弱卖出信号(-1) |
| 中期死叉(看空) | MA10下穿MA20 | 中卖出信号(-2) |
| 空头排列 | MA5<MA10<MA20<MA60 | 强卖出信号(-3) |
| 均线缠绕 | MA5/MA10/MA20差值<2% | 观望(0) |

```pseudo
function calc_ma_signal(stock):
    ma5, ma10, ma20, ma60 = get_ma(stock, [5,10,20,60])
    close = get_close(stock)
    ma5_prev, ma10_prev = get_ma_prev(stock, [5,10], days_ago=1)
    ma20_5d_ago = get_ma_n_days_ago(stock, 20, 5)

    signal = 0

    # 金叉死叉判定
    if ma5_prev <= ma10_prev and ma5 > ma10:  # MA5上穿MA10
        if ma20 > ma20_5d_ago:  # MA20向上
            signal += 1
    if ma5_prev >= ma10_prev and ma5 < ma10:  # MA5下穿MA10
        signal -= 1

    # 多头/空头排列
    if ma5 > ma10 > ma20 > ma60 and close > ma5:
        signal += 3
    elif ma5 < ma10 < ma20 < ma60:
        signal -= 3

    # 均线缠绕判定
    max_ma = max(ma5, ma10, ma20)
    min_ma = min(ma5, ma10, ma20)
    if (max_ma - min_ma) / min_ma < 0.02:
        signal = 0  # 方向不明

    return signal  # 正值看多，负值看空
```

### 3.2 量价关系信号

| 信号名称 | 触发条件 | 信号强度 |
|---------|---------|---------|
| 放量突破 | 收盘价创20日新高，且量比≥1.5且≤3.0 | 强买入(+3) |
| 温和放量上涨 | 涨幅>2%，量比1.2-1.5 | 中买入(+2) |
| 缩量回调 | 跌幅<3%，成交量<MA20量的0.7倍 | 弱买入(+1，健康回调) |
| 放量滞涨 | 量比>2.0，涨幅<1% | 中卖出(-2) |
| 放量下跌 | 跌幅>3%，量比>1.5 | 强卖出(-3) |
| 天量见天价 | 成交量创60日新高，但次日收阴 | 强卖出(-3) |
| 地量见地价 | 成交量创60日新低，且在重要支撑位附近 | 中买入(+2，底部信号) |

```pseudo
function calc_volume_price_signal(stock):
    close = get_close(stock)
    prev_close = get_close_prev(stock, 1)
    change_pct = (close - prev_close) / prev_close * 100
    volume = get_volume(stock)
    vol_ma20 = get_ma_volume(stock, 20)
    vol_ratio = volume / vol_ma20
    high_20 = get_highest_close(stock, 20)
    vol_high_60 = get_highest_volume(stock, 60)
    vol_low_60 = get_lowest_volume(stock, 60)

    signal = 0

    # 放量突破
    if close > high_20 and 1.5 <= vol_ratio <= 3.0:
        signal += 3
    # 温和放量上涨
    elif change_pct > 2 and 1.2 <= vol_ratio <= 1.5:
        signal += 2
    # 缩量回调
    elif -3 < change_pct < 0 and vol_ratio < 0.7:
        signal += 1
    # 放量滞涨
    elif vol_ratio > 2.0 and 0 <= change_pct < 1:
        signal -= 2
    # 放量下跌
    elif change_pct < -3 and vol_ratio > 1.5:
        signal -= 3
    # 天量见天价
    if volume >= vol_high_60 * 0.95:
        next_day_close = get_close_next(stock, 1)
        if next_day_close < close:
            signal -= 3
    # 地量
    if volume <= vol_low_60 * 1.05 and is_near_support(stock):
        signal += 2

    return signal
```

### 3.3 MACD信号

| 信号名称 | 触发条件 | 信号强度 |
|---------|---------|---------|
| 零轴上方金叉 | DIF>0 且 DIF上穿DEA | 强买入(+3) |
| 零轴下方金叉 | DIF<0 且 DIF上穿DEA | 弱买入(+1) |
| 零轴上方死叉 | DIF>0 且 DIF下穿DEA | 中卖出(-2) |
| 零轴下方死叉 | DIF<0 且 DIF下穿DEA | 强卖出(-3) |
| MACD柱状连续放大 | 红柱连续3天放大 | 持有(+1) |
| MACD柱状连续缩小 | 红柱连续3天缩小 | 减仓(-1) |
| MACD底背离 | 股价创新低但DIF不创新低 | 强买入(+3) |
| MACD顶背离 | 股价创新高但DIF不创新高 | 强卖出(-3) |

```pseudo
function calc_macd_signal(stock):
    dif, dea, hist = get_macd(stock, fast=12, slow=26, signal=9)
    dif_prev, dea_prev, hist_prev = get_macd_prev(stock, 1)
    signal = 0

    # 金叉判定
    if dif_prev <= dea_prev and dif > dea:
        if dif > 0: signal += 3   # 零轴上方金叉
        else: signal += 1          # 零轴下方金叉
    # 死叉判定
    elif dif_prev >= dea_prev and dif < dea:
        if dif > 0: signal -= 2   # 零轴上方死叉
        else: signal -= 3          # 零轴下方死叉

    # 柱状趋势
    hist_3days = get_macd_hist_n(stock, 3)
    if all(hist_3days[i] > hist_3days[i-1] for i in range(1,3)) and hist_3days[-1] > 0:
        signal += 1
    elif all(hist_3days[i] < hist_3days[i-1] for i in range(1,3)) and hist_3days[-1] > 0:
        signal -= 1

    # 背离判定（近30日）
    if is_price_new_low(stock, 30) and not is_dif_new_low(stock, 30):
        signal += 3  # 底背离
    if is_price_new_high(stock, 30) and not is_dif_new_high(stock, 30):
        signal -= 3  # 顶背离

    return signal
```

### 3.4 筹码分析信号

| 信号名称 | 触发条件 | 信号强度 |
|---------|---------|---------|
| 获利盘低位 | 当前价位获利盘<10% | 买入(+2，主力洗盘完毕概率大) |
| 获利盘高位 | 当前价位获利盘>90% | 卖出(-2，获利了结压力大) |
| 筹码单峰密集 | 90%筹码集中在<15%的价格区间 | 观察(方向选择前奏) |
| 筹码从上方下移 | 上方筹码向当前价位附近聚集 | 买入(+1，换手充分) |
| 成本集中度<10% | (90%成本上限 - 90%成本下限) / 中位成本 < 10% | 买入(+2，即将突破) |

```pseudo
function calc_chip_signal(stock):
    signal = 0
    close = get_close(stock)
    profit_ratio = get_profit_ratio(stock, close)  # 当前价位获利盘比例

    if profit_ratio < 0.10:
        signal += 2   # 底部筹码
    elif profit_ratio > 0.90:
        signal -= 2   # 顶部压力

    # 成本集中度
    cost_90_upper, cost_90_lower = get_cost_90_range(stock)
    median_cost = get_median_cost(stock)
    concentration = (cost_90_upper - cost_90_lower) / median_cost if median_cost > 0 else 999

    if concentration < 0.10:
        signal += 2   # 筹码高度集中

    return signal
```

### 3.5 支撑压力位计算方法

```pseudo
function calc_support_resistance(stock):
    """
    综合三种方法计算支撑压力位
    """
    close = get_close(stock)
    high = get_period_high(stock, 60)
    low = get_period_low(stock, 60)

    # 方法1：前高前低法
    recent_highs = get_local_highs(stock, 60)  # 近60日局部高点
    recent_lows = get_local_lows(stock, 60)    # 近60日局部低点
    resistance_1 = min([h for h in recent_highs if h > close], default=high)
    support_1 = max([l for l in recent_lows if l < close], default=low)

    # 方法2：均线支撑压力
    ma20 = get_ma(stock, 20)
    ma60 = get_ma(stock, 60)
    ma_support = min(ma20, ma60) if close > max(ma20, ma60) else min(ma20, ma60)
    ma_resistance = max(ma20, ma60) if close < min(ma20, ma60) else max(ma20, ma60)

    # 方法3：筹码密集区
    chip_peaks = get_chip_concentration_peaks(stock)  # 筹码密集价格
    chip_support = max([p for p in chip_peaks if p < close], default=low)
    chip_resistance = min([p for p in chip_peaks if p > close], default=high)

    # 综合取最近的
    support = max(support_1, ma_support, chip_support)
    resistance = min(resistance_1, ma_resistance, chip_resistance)

    return {
        'support_level': support,
        'resistance_level': resistance,
        'support_strength': calc_support_strength(stock, support),  # 0-3
        'resistance_strength': calc_resistance_strength(stock, resistance)  # 0-3
    }
```

### 3.6 综合买卖信号触发条件

```pseudo
function generate_trade_signal(stock):
    ma_signal = calc_ma_signal(stock)               # -3 ~ +3
    vol_signal = calc_volume_price_signal(stock)     # -3 ~ +3
    macd_signal = calc_macd_signal(stock)            # -3 ~ +3
    chip_signal = calc_chip_signal(stock)            # -2 ~ +2

    total_signal = ma_signal + vol_signal + macd_signal + chip_signal
    # 总范围: -11 ~ +11

    # 买入信号：至少3个指标中有2个给出正向信号，且总分≥5
    positive_count = sum(1 for s in [ma_signal, vol_signal, macd_signal, chip_signal] if s > 0)
    negative_count = sum(1 for s in [ma_signal, vol_signal, macd_signal, chip_signal] if s < 0)

    if total_signal >= 7 and positive_count >= 3:
        return "强买入"
    elif total_signal >= 5 and positive_count >= 2:
        return "买入"
    elif total_signal <= -7 and negative_count >= 3:
        return "强卖出"
    elif total_signal <= -5 and negative_count >= 2:
        return "卖出"
    elif total_signal >= 3:
        return "偏多观望"
    elif total_signal <= -3:
        return "偏空观望"
    else:
        return "中性观望"
```

---

## 4. 市场情绪监测指标阈值

### 4.1 涨跌家数比

| 状态 | 涨家数/跌家数比值 | 上涨家数占比 | 判定 |
|------|-----------------|------------|------|
| 强势牛市 | >3.0 | >75% | 情绪亢奋(+20分) |
| 牛市 | 2.0-3.0 | 60-75% | 情绪乐观(+15分) |
| 偏多震荡 | 1.2-2.0 | 50-60% | 情绪偏暖(+8分) |
| 均衡震荡 | 0.8-1.2 | 40-50% | 中性(+0分) |
| 偏空震荡 | 0.5-0.8 | 30-40% | 情绪偏冷(-8分) |
| 熊市 | 0.3-0.5 | 20-30% | 情绪悲观(-15分) |
| 强势熊市 | <0.3 | <20% | 情绪恐慌(-20分) |

### 4.2 涨停跌停数量

| 状态 | 涨停数 | 跌停数 | 判定 |
|------|-------|-------|------|
| 情绪亢奋 | >100只 | <10只 | 过热警告(+15分，但需警惕) |
| 情绪偏热 | 50-100只 | <20只 | 活跃(+10分) |
| 正常 | 20-50只 | 20-50只 | 中性(+0分) |
| 情绪偏冷 | <20只 | 50-100只 | 冷淡(-10分) |
| 恐慌 | <10只 | >100只 | 恐慌(-15分) |

### 4.3 北向资金连续流向

| 状态 | 条件 | 判定 |
|------|------|------|
| 强势流入 | 连续5日净流入，且累计>100亿 | 强看多(+15分) |
| 流入趋势 | 近5日中有4日净流入，累计>50亿 | 看多(+10分) |
| 温和流入 | 近5日累计净流入>20亿 | 偏多(+5分) |
| 中性 | 近5日累计净流入/流出<20亿 | 中性(0分) |
| 温和流出 | 近5日累计净流出>20亿 | 偏空(-5分) |
| 流出趋势 | 近5日中有4日净流出，累计>50亿 | 看空(-10分) |
| 强势流出 | 连续5日净流出，且累计>100亿 | 强看空(-15分) |

### 4.4 融资余额变化率

| 状态 | 5日融资余额变化率 | 判定 |
|------|-----------------|------|
| 加速流入 | >2% | 情绪过热(+10分，警惕) |
| 温和流入 | 0.5-2% | 偏多(+5分) |
| 平稳 | -0.5%~0.5% | 中性(0分) |
| 温和流出 | -2%~-0.5% | 偏空(-5分) |
| 加速流出 | <-2% | 恐慌(-10分) |

### 4.5 市场环境综合评分

```pseudo
function calc_market_sentiment():
    score = 50  # 基准分50

    # 涨跌家数（±20）
    advance_decline_ratio = get_advance_count() / max(get_decline_count(), 1)
    if advance_decline_ratio > 3.0: score += 20
    elif advance_decline_ratio > 2.0: score += 15
    elif advance_decline_ratio > 1.2: score += 8
    elif advance_decline_ratio > 0.8: score += 0
    elif advance_decline_ratio > 0.5: score -= 8
    elif advance_decline_ratio > 0.3: score -= 15
    else: score -= 20

    # 涨停跌停（±15）
    limit_up = get_limit_up_count()
    limit_down = get_limit_down_count()
    if limit_up > 100 and limit_down < 10: score += 15
    elif limit_up > 50 and limit_down < 20: score += 10
    elif limit_down > 100 and limit_up < 10: score -= 15
    elif limit_down > 50 and limit_up < 20: score -= 10

    # 北向资金（±15）
    north_5d = get_north_fund_5d_sum()
    north_days_positive = get_north_positive_days(5)
    if north_days_positive == 5 and north_5d > 10000000000: score += 15
    elif north_days_positive >= 4 and north_5d > 5000000000: score += 10
    elif north_5d > 2000000000: score += 5
    elif north_5d < -10000000000: score -= 15
    elif north_5d < -5000000000: score -= 10
    elif north_5d < -2000000000: score -= 5

    # 融资余额（±10）
    margin_change_5d = get_margin_balance_change_rate(5)
    if margin_change_5d > 2: score += 10
    elif margin_change_5d > 0.5: score += 5
    elif margin_change_5d < -2: score -= 10
    elif margin_change_5d < -0.5: score -= 5

    # 限制在0-100范围
    score = max(0, min(100, score))

    return score

function map_score_to_position(score):
    """市场情绪分映射到建议仓位"""
    if score >= 80: return {"max_position": 0.8, "advice": "积极进攻"}
    elif score >= 65: return {"max_position": 0.6, "advice": "正常偏多"}
    elif score >= 50: return {"max_position": 0.5, "advice": "均衡配置"}
    elif score >= 35: return {"max_position": 0.3, "advice": "防御为主"}
    elif score >= 20: return {"max_position": 0.15, "advice": "极度防御"}
    else: return {"max_position": 0.0, "advice": "空仓观望"}
```

---

## 5. 完整回测评估标准

### 5.1 年化收益率

| 等级 | 阈值 | 说明 |
|------|------|------|
| 优秀 | ≥30% | 显著跑赢市场 |
| 良好 | 15-30% | 稳定跑赢沪深300 |
| 及格 | 8-15% | 略跑赢市场 |
| 不及格 | <8% | 低于无风险收益+风险溢价 |

### 5.2 最大回撤

| 等级 | 阈值 | 说明 |
|------|------|------|
| 优秀 | <10% | 极低回撤 |
| 良好 | 10-20% | 可接受范围 |
| 及格 | 20-30% | 需要优化 |
| 不及格 | >30% | 风控失效 |

### 5.3 夏普比率

| 等级 | 阈值 | 说明 |
|------|------|------|
| 优秀 | ≥2.0 | 极佳风险调整收益 |
| 良好 | 1.5-2.0 | 良好风险收益比 |
| 及格 | 1.0-1.5 | 一般 |
| 不及格 | <1.0 | 收益不能补偿风险 |

### 5.4 胜率与盈亏比

| 组合 | 判定 | 说明 |
|------|------|------|
| 胜率≥60% + 盈亏比≥1.5 | 优秀 | 高胜率+高盈亏比 |
| 胜率≥50% + 盈亏比≥2.0 | 良好 | 靠盈亏比取胜 |
| 胜率≥65% + 盈亏比≥1.0 | 良好 | 靠胜率取胜 |
| 胜率<45% + 盈亏比<1.5 | 不及格 | 双低 |
| 胜率≥45% + 盈亏比≥1.5 | 及格 | 勉强可用 |

### 5.5 综合评判规则

```pseudo
function evaluate_backtest(result):
    """
    综合评判策略回测结果
    """
    annual_return = result['annual_return']
    max_drawdown = result['max_drawdown']
    sharpe = result['sharpe_ratio']
    win_rate = result['win_rate']
    profit_loss_ratio = result['profit_loss_ratio']
    trade_count = result['total_trades']
    calmar_ratio = annual_return / max_drawdown if max_drawdown > 0 else 999

    scores = {}

    # 年化收益评分 (0-25)
    if annual_return >= 30: scores['return'] = 25
    elif annual_return >= 15: scores['return'] = 18
    elif annual_return >= 8: scores['return'] = 10
    else: scores['return'] = 0

    # 最大回撤评分 (0-25)
    if max_drawdown < 10: scores['drawdown'] = 25
    elif max_drawdown < 20: scores['drawdown'] = 18
    elif max_drawdown < 30: scores['drawdown'] = 10
    else: scores['drawdown'] = 0

    # 夏普比率评分 (0-25)
    if sharpe >= 2.0: scores['sharpe'] = 25
    elif sharpe >= 1.5: scores['sharpe'] = 18
    elif sharpe >= 1.0: scores['sharpe'] = 10
    else: scores['sharpe'] = 0

    # 胜率盈亏比组合评分 (0-25)
    if win_rate >= 60 and profit_loss_ratio >= 1.5: scores['trade_quality'] = 25
    elif (win_rate >= 50 and profit_loss_ratio >= 2.0) or \
         (win_rate >= 65 and profit_loss_ratio >= 1.0): scores['trade_quality'] = 18
    elif win_rate >= 45 and profit_loss_ratio >= 1.5: scores['trade_quality'] = 10
    else: scores['trade_quality'] = 0

    total = sum(scores.values())  # 满分100

    # 附加校验
    warnings = []
    if trade_count < 30:
        warnings.append("交易次数不足30次，统计意义不足")
    if calmar_ratio < 1.0:
        warnings.append("Calmar比率<1.0，收益不能覆盖回撤风险")
    if max_drawdown > 25 and annual_return < 20:
        warnings.append("回撤过大而收益不足，策略需优化")

    # 最终判定
    if total >= 80 and len(warnings) == 0:
        verdict = "策略优秀，可投入实盘"
    elif total >= 60:
        verdict = "策略良好，优化后可实盘"
    elif total >= 40:
        verdict = "策略及格，需要重大优化"
    else:
        verdict = "策略不及格，不建议实盘"

    return {
        'total_score': total,
        'detail_scores': scores,
        'calmar_ratio': calmar_ratio,
        'verdict': verdict,
        'warnings': warnings
    }
```

---

## 6. 实盘交易完整风控规则

### 6.1 仓位管理规则

| 规则项 | 条件 | 仓位限制 |
|-------|------|---------|
| 单票最大仓位 | 任何情况下 | ≤25%总资金 |
| 单票建仓初始仓位 | 首次买入 | ≤10%总资金 |
| 加仓条件 | 持仓盈利≥5%且趋势持续 | 每次加仓≤5%总资金 |
| 最大持股数量 | 总资金<100万 | ≤5只 |
| 最大持股数量 | 总资金100-500万 | ≤8只 |
| 最大持股数量 | 总资金>500万 | ≤12只 |
| 总仓位-牛市(情绪≥80) | 市场环境评分≥80 | 总仓位上限80% |
| 总仓位-偏多(65-80) | 市场环境评分65-80 | 总仓位上限60% |
| 总仓位-震荡(50-65) | 市场环境评分50-65 | 总仓位上限50% |
| 总仓位-偏空(35-50) | 市场环境评分35-50 | 总仓位上限30% |
| 总仓位-熊市(20-35) | 市场环境评分20-35 | 总仓位上限15% |
| 总仓位-恐慌(<20) | 市场环境评分<20 | 空仓 |

```pseudo
function calc_position_limit(total_capital, market_score, current_holdings):
    # 确定总仓位上限
    if market_score >= 80: max_total_position = 0.80
    elif market_score >= 65: max_total_position = 0.60
    elif market_score >= 50: max_total_position = 0.50
    elif market_score >= 35: max_total_position = 0.30
    elif market_score >= 20: max_total_position = 0.15
    else: max_total_position = 0.0

    # 确定最大持股数
    if total_capital < 1000000: max_stocks = 5
    elif total_capital < 5000000: max_stocks = 8
    else: max_stocks = 12

    # 单票最大仓位
    max_single = 0.25
    # 单票初始建仓
    init_single = 0.10
    # 单次加仓
    add_per_time = 0.05

    return {
        'max_total_position': max_total_position,
        'max_stocks': max_stocks,
        'max_single_position': max_single,
        'init_position': init_single,
        'add_position_per_time': add_per_time,
        'available_new_position': max_total_position - sum(current_holdings)
    }
```

### 6.2 止损规则

| 止损类型 | 条件 | 执行动作 |
|---------|------|---------|
| 固定止损 | 买入后亏损达到-7% | 无条件全部卖出 |
| 成本止损(强势股) | 买入后跌破买入价-5%，且持有<5日 | 全部卖出 |
| 均线止损 | 收盘价跌破MA20，且MA20向下拐头 | 减仓50% |
| 趋势止损 | 收盘价跌破MA60 | 全部清仓 |
| 动态止损(浮盈保护) | 最高浮盈≥15%后回落至盈利<5% | 全部卖出 |
| 动态止损(追踪) | 从最高点回落≥10% | 全部卖出 |
| 条件止损-放量破位 | 跌破重要支撑位+量比>1.5 | 全部卖出 |
| 条件止损-利空止损 | 重大利空(业绩暴雷/被ST/被调查) | 次日开盘即卖 |

```pseudo
function check_stop_loss(holding):
    """
    每日收盘后检查所有持仓的止损条件
    返回需要止损的操作列表
    """
    actions = []
    cost = holding['avg_cost']
    close = holding['current_close']
    highest = holding['highest_since_buy']
    hold_days = holding['hold_days']
    pnl_pct = (close - cost) / cost * 100
    drawdown_from_high = (highest - close) / highest * 100
    max_profit_pct = (highest - cost) / cost * 100

    # 1. 固定止损 -7%
    if pnl_pct <= -7:
        actions.append({"action": "sell_all", "reason": "固定止损-7%触发", "priority": 1})
        return actions  # 最高优先级，直接返回

    # 2. 成本止损（短期强势股）
    if pnl_pct <= -5 and hold_days < 5:
        actions.append({"action": "sell_all", "reason": "成本止损-5%(持仓<5日)", "priority": 2})
        return actions

    # 3. 动态止损 - 浮盈保护
    if max_profit_pct >= 15 and pnl_pct < 5:
        actions.append({"action": "sell_all", "reason": "浮盈保护止损(盈利回吐过多)", "priority": 2})
        return actions

    # 4. 动态追踪止损
    if drawdown_from_high >= 10:
        actions.append({"action": "sell_all", "reason": "追踪止损(从高点回落10%)", "priority": 3})
        return actions

    # 5. 趋势止损
    ma60 = get_ma(holding['stock'], 60)
    if close < ma60:
        actions.append({"action": "sell_all", "reason": "趋势止损(跌破MA60)", "priority": 4})
        return actions

    # 6. 均线止损
    ma20 = get_ma(holding['stock'], 20)
    ma20_prev = get_ma_prev(holding['stock'], 20, 3)
    if close < ma20 and ma20 < ma20_prev:  # 跌破且拐头
        actions.append({"action": "sell_half", "reason": "均线止损(跌破MA20拐头向下)", "priority": 5})

    # 7. 条件止损-放量破位
    support = get_support_level(holding['stock'])
    vol_ratio = get_volume_ratio(holding['stock'])
    if close < support and vol_ratio > 1.5:
        actions.append({"action": "sell_all", "reason": "放量破位止损", "priority": 3})

    return actions
```

### 6.3 止盈规则

| 止盈类型 | 条件 | 执行动作 |
|---------|------|---------|
| 第一目标止盈 | 盈利达到+15% | 卖出1/3仓位 |
| 第二目标止盈 | 盈利达到+30% | 再卖出1/3仓位 |
| 第三目标止盈 | 盈利达到+50% | 剩余全部卖出 |
| 追踪止盈 | 盈利>20%后，从最高点回落≥8% | 剩余全部卖出 |
| 技术止盈 | MACD顶背离 + 放量滞涨 | 卖出50% |
| 时间止盈 | 持股超过20个交易日且收益<5% | 全部卖出(资金效率) |
| 涨停板止盈 | 打开涨停板(涨停后回落) | 全部卖出 |

```pseudo
function check_take_profit(holding):
    actions = []
    cost = holding['avg_cost']
    close = holding['current_close']
    highest = holding['highest_since_buy']
    hold_days = holding['hold_days']
    pnl_pct = (close - cost) / cost * 100
    drawdown_from_high = (highest - close) / highest * 100
    remaining_ratio = holding['remaining_ratio']  # 剩余仓位比例(初始为1.0)

    # 分批止盈
    if pnl_pct >= 50 and remaining_ratio > 0:
        actions.append({"action": "sell_all_remaining", "reason": "第三目标止盈+50%"})
    elif pnl_pct >= 30 and remaining_ratio > 0.34:
        actions.append({"action": "sell_one_third", "reason": "第二目标止盈+30%"})
    elif pnl_pct >= 15 and remaining_ratio > 0.67:
        actions.append({"action": "sell_one_third", "reason": "第一目标止盈+15%"})

    # 追踪止盈
    if pnl_pct > 20 and drawdown_from_high >= 8:
        actions.append({"action": "sell_all_remaining", "reason": "追踪止盈(从高点回落8%)"})

    # 技术止盈
    stock = holding['stock']
    if is_macd_top_divergence(stock) and is_volume_stagnation(stock):
        actions.append({"action": "sell_half", "reason": "技术止盈(MACD顶背离+放量滞涨)"})

    # 时间止盈
    if hold_days > 20 and pnl_pct < 5:
        actions.append({"action": "sell_all", "reason": "时间止盈(持仓超20日收益<5%)"})

    # 涨停板打开止盈
    if was_limit_up_today(stock) and close < get_limit_up_price(stock):
        actions.append({"action": "sell_all", "reason": "涨停板打开止盈"})

    return actions
```

### 6.4 单日最大亏损限制

```pseudo
function check_daily_loss_limit(portfolio):
    """
    单日总资产亏损限制
    """
    daily_pnl = portfolio['today_pnl']
    total_asset = portfolio['total_asset']
    daily_loss_pct = daily_pnl / total_asset * 100

    # 单日最大亏损3%总资产
    if daily_loss_pct <= -3:
        return {
            "action": "全面止损",
            "detail": "单日亏损达3%，清仓所有亏损标的",
            "lock_trading": True,  # 当日不再开新仓
            "lock_duration": 1     # 锁定1个交易日
        }
    # 单日亏损2%警告
    elif daily_loss_pct <= -2:
        return {
            "action": "停止买入",
            "detail": "单日亏损达2%，当日停止新增买入",
            "lock_trading": False,
            "sell_weakest": True  # 卖出最弱持仓
        }
    # 连续亏损检查
    consecutive_loss_days = get_consecutive_loss_days(portfolio)
    if consecutive_loss_days >= 3:
        return {
            "action": "减半仓位",
            "detail": "连续亏损3日，总仓位降至当前一半",
            "reduce_position": 0.5
        }

    return {"action": "正常", "detail": "风控正常"}
```

### 6.5 黑名单规则

| 规则 | 条件 | 处理 |
|------|------|------|
| ST/*ST股票 | 股票名称含"ST" | 禁止买入 |
| 次新股 | 上市不足60个交易日 | 禁止买入 |
| 高商誉股 | 商誉/净资产>50% | 禁止买入 |
| 高质押股 | 大股东质押比例>60% | 禁止买入 |
| 面值退市风险 | 收盘价<2元 | 禁止买入 |
| 近期被处罚 | 近6个月内被证监会/交易所处罚 | 禁止买入 |
| 连续亏损 | 连续2年扣非净利润为负 | 禁止买入 |
| 停牌频繁 | 近半年停牌超过3次 | 禁止买入 |
| 注册制新股(科创/创业) | 上市未满20日的20CM个股 | 禁止买入 |
| 当日已涨停 | 当前价格=涨停价 | 禁止追涨停(除非打板策略) |

```pseudo
function check_blacklist(stock):
    """
    返回是否在黑名单及原因
    """
    reasons = []

    if "ST" in stock.name or "*ST" in stock.name:
        reasons.append("ST股票")

    if get_listing_days(stock) < 60:
        reasons.append("次新股(上市不足60日)")

    if get_goodwill_ratio(stock) > 50:
        reasons.append("高商誉(>50%)")

    if get_major_holder_pledge_ratio(stock) > 60:
        reasons.append("高质押(>60%)")

    if get_close(stock) < 2.0:
        reasons.append("面值退市风险(<2元)")

    if has_recent_penalty(stock, months=6):
        reasons.append("近6月被处罚")

    if get_consecutive_loss_years(stock) >= 2:
        reasons.append("连续2年亏损")

    if get_close(stock) >= get_limit_up_price(stock):
        reasons.append("当日已涨停")

    # 科创板/创业板注册制新股
    if is_kcb_or_cyb_registration(stock) and get_listing_days(stock) < 20:
        reasons.append("注册制新股未满20日")

    is_blocked = len(reasons) > 0
    return {"blocked": is_blocked, "reasons": reasons}
```

### 6.6 交易频率限制

| 规则 | 限制 | 说明 |
|------|------|------|
| 单票日内交易 | T+1制度下不允许日内回转 | A股限制 |
| 单日最大买入次数 | ≤3次(3只不同股票或同一只分3次) | 避免冲动交易 |
| 单日最大卖出次数 | ≤5次 | 允许止损操作 |
| 单周换手率 | 组合周换手率≤30% | 避免频繁操作 |
| 买入冷静期 | 止损卖出后同一标的24小时内不得买回 | 避免情绪化操作 |
| 新建仓冷静期 | 单日亏损>2%后次日不开新仓 | 避免报复性交易 |
| 同一行业集中度 | 同行业持仓≤40%总仓位 | 分散行业风险 |

```pseudo
function check_trade_frequency(portfolio, trade_request):
    """
    检查交易频率是否符合规则
    """
    today_buys = get_today_buy_count(portfolio)
    today_sells = get_today_sell_count(portfolio)
    week_turnover = get_week_turnover_rate(portfolio)

    # T+1检查
    if trade_request.type == "sell":
        if was_bought_today(trade_request.stock):
            return {"allowed": False, "reason": "T+1限制，当日买入不可卖出"}

    # 买入次数限制
    if trade_request.type == "buy":
        if today_buys >= 3:
            return {"allowed": False, "reason": "单日买入次数已达上限(3次)"}

    # 卖出次数限制
    if trade_request.type == "sell":
        if today_sells >= 5:
            return {"allowed": False, "reason": "单日卖出次数已达上限(5次)"}

    # 周换手率
    if week_turnover > 30:
        if trade_request.type == "buy":
            return {"allowed": False, "reason": "本周换手率已超30%"}

    # 冷静期检查
    if trade_request.type == "buy":
        stock = trade_request.stock
        last_stop_loss_time = get_last_stop_loss_time(stock)
        if last_stop_loss_time and hours_since(last_stop_loss_time) < 24:
            return {"allowed": False, "reason": "止损后24小时冷静期"}

        # 单日亏损后冷静
        yesterday_loss = get_yesterday_loss_pct(portfolio)
        if yesterday_loss < -2:
            return {"allowed": False, "reason": "前日亏损>2%，今日不开新仓"}

    # 行业集中度
    if trade_request.type == "buy":
        industry = get_industry(trade_request.stock)
        industry_exposure = get_industry_exposure(portfolio, industry)
        if industry_exposure + trade_request.amount / portfolio['total_asset'] > 0.40:
            return {"allowed": False, "reason": f"行业{industry}集中度将超40%"}

    return {"allowed": True, "reason": ""}
```

---

## 附录：核心数据源清单

| 数据类别 | 推荐数据源 | 更新频率 |
|---------|-----------|---------|
| 行情数据(日K) | Tushare/AKShare/通达信数据接口 | 每日收盘后 |
| 财务数据 | 东方财富/同花顺iFind/Wind | 季报发布后 |
| 资金流向 | Level2逐笔/东方财富资金流 | 实时/日频 |
| 北向资金 | 沪深港通每日数据 | 每日收盘后 |
| 龙虎榜 | 交易所公开信息 | 当日晚间 |
| 融资融券 | 交易所两融数据 | T+1日 |
| 股东数据 | 季报/半年报/年报 | 季频 |
| 大宗交易 | 交易所公开信息 | 当日晚间 |

---

## 附录：A股特殊规则适配

| 规则 | 适配要求 |
|------|---------|
| T+1交易 | 买入后次日方可卖出，止损信号当日收盘确认，次日开盘执行 |
| 涨跌停限制 | 主板±10%，科创/创业板±20%，ST±5%；涨停无法买入，跌停无法卖出 |
| 集合竞价 | 9:15-9:25集合竞价，9:15-9:20可撤单，9:20-9:25不可撤单 |
| 尾盘集合竞价 | 14:57-15:00集合竞价成交 |
| 涨停板买入 | 需在集合竞价阶段或开盘瞬间挂单，按价格优先时间优先 |
| 除权除息 | 复权处理技术指标，前复权计算均线 |
| 停牌处理 | 停牌期间不计入持仓天数，复牌首日根据补跌/补涨情况特殊处理 |
| 节假日 | 长假前(春节/国庆)减仓至≤30%，避免不确定性 |
