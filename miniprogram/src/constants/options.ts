export const EDUCATIONS = ['高中及以下', '大专', '本科', '硕士', '博士']
export const INCOMES = ['10万以下', '10-15万', '15-20万', '20-30万', '30-50万', '50万以上']
export const MARITAL = ['未婚', '离异', '丧偶']
export const HOUSING = ['已购房', '租房', '与家人同住', '计划购房']
export const CARS = ['已购车', '未购车', '计划购车']
export const CITIES = ['杭州', '上海', '北京', '深圳', '广州', '成都', '南京', '苏州']
export const REPORT_REASONS = ['虚假资料', '骚扰广告', '不当言论', '诈骗嫌疑', '其他']
export const EMOJIS = ['😊', '😄', '😉', '😍', '🥰', '😘', '🤗', '🌹', '❤️', '✨', '🍀', '☕', '🌙', '🤝', '💐', '🎉']

export const BIRTH_YEARS: number[] = []
for (let year = 2006; year >= 1970; year -= 1) BIRTH_YEARS.push(year)

export const HEIGHTS: number[] = []
for (let height = 145; height <= 200; height += 1) HEIGHTS.push(height)

export const COMMISSION_TIERS = [
  { code: 'T1', range: '上月不足 ¥1,000', rate: '10%', desc: '新入驻红娘首月默认' },
  { code: 'T2', range: '¥1,000 – ¥4,999', rate: '15%', desc: '兼职活跃红娘' },
  { code: 'T3', range: '¥5,000 – ¥14,999', rate: '20%', desc: '资深红娘' },
  { code: 'T4', range: '¥15,000 – ¥29,999', rate: '25%', desc: '核心合伙人预备' },
  { code: 'T5', range: '¥30,000 及以上', rate: '30%', desc: '头部标杆红娘' },
]

export const DEMO_ACCOUNTS = [
  { phone: '13900000001', password: 'Demo@123456', label: '嘉宾林清浅', hint: '已实名 · 杭州' },
  { phone: '13900000005', password: 'Demo@123456', label: '红娘王红梅', hint: '邀请码 XX888888' },
]

export const FALLBACK_TERMS = `欢迎使用喜+喜。本协议是你与平台之间关于注册、登录、资料展示、牵线沟通、会员购买及红娘服务的约定。

1. 你应提供真实、合法的个人资料，不得冒用他人身份或发布违法违规内容。
2. 牵线、聊天、关注、拉黑与举报功能需遵守平台规则。发起牵线会消耗当日额度、赠送额度或牵线次卡。
3. 会员与次卡属于虚拟服务，支付成功后按商品说明生效；退款以平台人工审核规则为准。
4. 红娘推广、保护期与阶梯提成以平台公示及后台配置为准。审核模式下不展示分销收益承诺。
5. 平台可基于安全与合规对账号采取限制、下架或注销处理。`

export const FALLBACK_PRIVACY = `喜+喜重视你的个人信息保护。

1. 我们会收集手机号、资料、头像生活照、实名信息与聊天记录，用于账号登录、资料审核、牵线匹配与安全风控。
2. 身份证号仅以掩码展示，证件照存放在独立私有目录，不对外公开访问。
3. 未登录时仅可浏览脱敏推荐；完整资料中的年薪、房产车辆、职业与完整相册等仅向会员展示。
4. 你可在设置中查阅协议、补填邀请码，或申请注销账号。注销后我们将冻结账号并脱敏手机号与资料。
5. 未经你的同意，我们不会向无关第三方出售你的个人信息。`
