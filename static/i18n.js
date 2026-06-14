/**
 * 2026世界超大杯 — 多语言支持 (i18n)
 * 中文 / English / 日本語
 *
 * HTML 属性: data-i18n="key" — 自动替换
 * JS 调用:   t('key') — 获取翻译文本
 */

const LANG = {
  zh: {
    title: "2026世界超大杯",
    hero: "2026 世界杯预测引擎",
    heroSub: "基于 Elo + Poisson 分布 + Monte Carlo 模拟 | 14层贝叶斯校准链 | 10000次完整锦标赛推演",
    navOverview: "概览",
    navLive: "实时",
    navPlayerStatus: "球员",
    navGroups: "小组赛",
    navPredict: "预测",
    navBracket: "淘汰赛",
    navTeams: "球队",
    navBetting: "投注",
    navHonors: "荣誉",
    navBriefing: "简报",
    navPush: "推送",
    navLeaderboard: "排行",
    navArena: "擂台",
    championProb: "夺冠概率排行",
    groupStage: "小组赛",
    h2hTitle: "H2H 对战预测",
    bracketTitle: "淘汰赛对阵图",
    teamsTitle: "48支球队分析",
    modelPerformance: "模型性能",
    backtestTitle: "历史回测验证",
    liveTitle: "今日赛程 & 实时比分",
    playerStatusTitle: "核心球员状态",
    newsTitle: "快讯",
    bettingTitle: "模拟投注追踪",
    bracketSimTitle: "淘汰赛路径推演",
    honorsTitle: "个人荣誉预测",
    briefingTitle: "AI 赛前简报",
    selectTeamA: "选择球队A",
    selectTeamB: "选择球队B",
    startPredict: "开始预测",
    fusionToggle: "模型融合",
    fusionDesc: "（原始 Poisson / 融合模型）",
    winLabel: "胜",
    drawLabel: "平",
    loseLabel: "负",
    expectedGoals: "预期进球",
    topScores: "Top 5 最可能比分",
    keyFactors: "关键因素分析",
    eloCompare: "Elo 对比",
    attackEfficiency: "进攻效率",
    defenseStrength: "防守强度",
    recentForm: "近期状态",
    h2hHistory: "交锋历史",
    modelProb: "模型概率",
    marketOdds: "市场赔率",
    kellyRecommend: "凯利推荐",
    goldenBoot: "最佳射手预测",
    mostAssists: "助攻王预测",
    goldenBall: "金球奖预测",
    export: "导出",
    exportJSON: "导出 JSON",
    exportCSV: "导出 CSV",
    exportReport: "导出报告",
    exportExcel: "导出 Excel",
    oddsRefresh: "赔率刷新",
    newsRefresh: "新闻刷新",
    dataStatus: "数据状态",
    footer1: "2026世界超大杯 © 2026 | Elo评分 + 泊松分布 + 蒙特卡洛模拟",
    footer2: "数据来源: FIFA排名, World Football Elo, Transfermarkt | 仅供娱乐参考",
    noData: "加载中",
    loadFailed: "数据加载失败，请刷新页面重试",
    selectTwoTeams: "请选择两支球队",
    selectDifferentTeams: "请选择不同的球队",
    champion: "冠军",
    runnerUp: "亚军",
    thirdPlace: "季军",
    confirmation: "确认",
    cancel: "取消",
    betType1X2: "胜平负",
    betTypeAsian: "亚洲盘口",
    betTypeOverUnder: "大小球",
    stake: "投注金额",
    stakePlaceholder: "投注额",
    placeBet: "下注",
    settleBet: "结算",
    bankBalance: "余额",
    roi: "收益率",
    winRate: "胜率",
    maxDrawdown: "最大回撤",
    sharpeRatio: "夏普比率",
    pathDifficulty: "路径难度排行",
    teamPath: "球队淘汰赛路径",
    groupScenarios: "小组出线推演",
    playerDetail: "球员详情",
    briefGenerate: "生成简报",
    noMatchSelected: "请先选择两支球队",
    language: "语言",
    rankCol: "排名",
    nameCol: "球队",
    eloCol: "Elo",
    confCol: "区域",
    probCol: "概率",
    langLabel: "中",
    enLabel: "EN",
    jaLabel: "日",
    simBetTitle: "模拟下注",
    pickHome: "主胜",
    pickDraw: "平局",
    pickAway: "客胜",
    briefingSelect: "选择对阵球队",
    exportTitle: "数据导出",
    pushTitle: "赛前推送",
    lbTitle: "预测排行榜",
    arenaTitle: "模拟投注擂台",
    arenaPlaceholder: "玩家名称",
    arenaJoin: "加入擂台",
    arenaAIBet: "AI 自动投注",
  },

  en: {
    title: "Pitch Oracle 2026",
    hero: "World Cup Prediction Engine",
    heroSub: "Powered by Elo + Poisson + Monte Carlo | 14-layer Bayesian calibration | 10,000 tournament simulations",
    navOverview: "Overview",
    navLive: "Live",
    navPlayerStatus: "Players",
    navGroups: "Groups",
    navPredict: "Predict",
    navBracket: "Bracket",
    navTeams: "Teams",
    navBetting: "Betting",
    navHonors: "Honors",
    navBriefing: "Briefing",
    navPush: "Push",
    navLeaderboard: "Rank",
    navArena: "Arena",
    championProb: "Champion Probabilities",
    groupStage: "Group Stage",
    h2hTitle: "Head-to-Head Prediction",
    bracketTitle: "Knockout Bracket",
    teamsTitle: "48 Teams Analysis",
    modelPerformance: "Model Performance",
    backtestTitle: "Historical Backtest",
    liveTitle: "Today's Matches & Live Scores",
    playerStatusTitle: "Core Player Status",
    newsTitle: "News Flash",
    bettingTitle: "Betting Tracker",
    bracketSimTitle: "Bracket Path Simulator",
    honorsTitle: "Individual Awards Prediction",
    briefingTitle: "AI Match Briefing",
    selectTeamA: "Select Team A",
    selectTeamB: "Select Team B",
    startPredict: "Predict",
    fusionToggle: "Model Fusion",
    fusionDesc: "(Original Poisson / Fusion Model)",
    winLabel: "Win",
    drawLabel: "Draw",
    loseLabel: "Loss",
    expectedGoals: "Expected Goals",
    topScores: "Top 5 Most Likely Scores",
    keyFactors: "Key Factor Analysis",
    eloCompare: "Elo Comparison",
    attackEfficiency: "Attack Efficiency",
    defenseStrength: "Defense Strength",
    recentForm: "Recent Form",
    h2hHistory: "H2H History",
    modelProb: "Model Probability",
    marketOdds: "Market Odds",
    kellyRecommend: "Kelly Recommendation",
    goldenBoot: "Golden Boot Prediction",
    mostAssists: "Most Assists Prediction",
    goldenBall: "Golden Ball Prediction",
    export: "Export",
    exportJSON: "Export JSON",
    exportCSV: "Export CSV",
    exportReport: "Export Report",
    exportExcel: "Export Excel",
    oddsRefresh: "Odds Refresh",
    newsRefresh: "News Refresh",
    dataStatus: "Data Status",
    footer1: "Pitch Oracle 2026 © 2026 | Elo + Poisson + Monte Carlo",
    footer2: "Data: FIFA Rankings, World Football Elo, Transfermarkt | For entertainment only",
    noData: "Loading",
    loadFailed: "Failed to load data. Please refresh.",
    selectTwoTeams: "Please select two teams",
    selectDifferentTeams: "Please select different teams",
    champion: "Champion",
    runnerUp: "Runner-up",
    thirdPlace: "Third Place",
    confirmation: "Confirm",
    cancel: "Cancel",
    betType1X2: "Win/Draw/Loss",
    betTypeAsian: "Asian Handicap",
    betTypeOverUnder: "Over/Under",
    stake: "Stake",
    stakePlaceholder: "Stake Amount",
    placeBet: "Place Bet",
    settleBet: "Settle",
    bankBalance: "Balance",
    roi: "ROI",
    winRate: "Win Rate",
    maxDrawdown: "Max Drawdown",
    sharpeRatio: "Sharpe Ratio",
    pathDifficulty: "Path Difficulty Ranking",
    teamPath: "Team Path",
    groupScenarios: "Group Scenarios",
    playerDetail: "Player Details",
    briefGenerate: "Generate Briefing",
    noMatchSelected: "Please select two teams first",
    language: "Language",
    rankCol: "Rank",
    nameCol: "Team",
    eloCol: "Elo",
    confCol: "Conf.",
    probCol: "Prob.",
    langLabel: "中",
    enLabel: "EN",
    jaLabel: "日",
    simBetTitle: "Simulated Bet",
    pickHome: "Home",
    pickDraw: "Draw",
    pickAway: "Away",
    briefingSelect: "Select Teams",
    exportTitle: "Export Data",
    pushTitle: "Pre-Match Push",
    lbTitle: "Prediction Leaderboard",
    arenaTitle: "Betting Arena",
    arenaPlaceholder: "Player Name",
    arenaJoin: "Join Arena",
    arenaAIBet: "AI Auto Bet",
  },

  ja: {
    title: "ピッチオラクル2026",
    hero: "ワールドカップ予測エンジン",
    heroSub: "Elo + ポアソン分布 + モンテカルロ | 14層ベイズ補正 | 10,000回シミュレーション",
    navOverview: "概要",
    navLive: "ライブ",
    navPlayerStatus: "選手",
    navGroups: "グループ",
    navPredict: "予測",
    navBracket: "トーナメント",
    navTeams: "チーム",
    navBetting: "ベッティング",
    navHonors: "表彰",
    navBriefing: "ブリーフィング",
    navPush: "プッシュ",
    navLeaderboard: "ランク",
    navArena: "アリーナ",
    championProb: "優勝確率ランキング",
    groupStage: "グループステージ",
    h2hTitle: "直接対決予測",
    bracketTitle: "トーナメント表",
    teamsTitle: "48チーム分析",
    modelPerformance: "モデル性能",
    backtestTitle: "バックテスト検証",
    liveTitle: "本日の試合 & ライブスコア",
    playerStatusTitle: "主力選手状況",
    newsTitle: "ニュース速報",
    bettingTitle: "ベッティング管理",
    bracketSimTitle: "勝ち上がり経路分析",
    honorsTitle: "個人賞予測",
    briefingTitle: "AI プレビュー",
    selectTeamA: "チームA選択",
    selectTeamB: "チームB選択",
    startPredict: "予測開始",
    fusionToggle: "モデル統合",
    fusionDesc: "（元のポアソン / 統合モデル）",
    winLabel: "勝",
    drawLabel: "分",
    loseLabel: "負",
    expectedGoals: "期待ゴール",
    topScores: "最も可能性の高いスコア Top5",
    keyFactors: "主要分析",
    eloCompare: "Elo比較",
    attackEfficiency: "攻撃効率",
    defenseStrength: "守備力",
    recentForm: "直近成績",
    h2hHistory: "対戦成績",
    modelProb: "モデル確率",
    marketOdds: "市場オッズ",
    kellyRecommend: "ケリー推奨",
    goldenBoot: "得点王予測",
    mostAssists: "アシスト王予測",
    goldenBall: "MVP予測",
    export: "エクスポート",
    exportJSON: "JSON出力",
    exportCSV: "CSV出力",
    exportReport: "レポート出力",
    exportExcel: "Excel出力",
    oddsRefresh: "オッズ更新",
    newsRefresh: "ニュース更新",
    dataStatus: "データ状態",
    footer1: "ピッチオラクル2026 © 2026 | Elo + ポアソン分布 + モンテカルロ",
    footer2: "データ: FIFAランキング, World Football Elo, Transfermarkt | 娯楽目的のみ",
    noData: "読み込み中",
    loadFailed: "データの読み込みに失敗しました",
    selectTwoTeams: "2チームを選択してください",
    selectDifferentTeams: "異なるチームを選択してください",
    champion: "優勝",
    runnerUp: "準優勝",
    thirdPlace: "3位",
    confirmation: "確認",
    cancel: "キャンセル",
    betType1X2: "勝負予想",
    betTypeAsian: "アジアンハンデ",
    betTypeOverUnder: "オーバー/アンダー",
    stake: "賭け金",
    stakePlaceholder: "賭け金",
    placeBet: "賭ける",
    settleBet: "清算",
    bankBalance: "残高",
    roi: "収益率",
    winRate: "勝率",
    maxDrawdown: "最大ドローダウン",
    sharpeRatio: "シャープレシオ",
    pathDifficulty: "経路難易度",
    teamPath: "勝ち上がり経路",
    groupScenarios: "グループ突破確率",
    playerDetail: "選手詳細",
    briefGenerate: "プレビュー生成",
    noMatchSelected: "先に2チームを選んでください",
    language: "言語",
    rankCol: "順位",
    nameCol: "チーム",
    eloCol: "Elo",
    confCol: "地域",
    probCol: "確率",
    langLabel: "中",
    enLabel: "EN",
    jaLabel: "日",
    simBetTitle: "模擬ベット",
    pickHome: "ホーム",
    pickDraw: "ドロー",
    pickAway: "アウェイ",
    briefingSelect: "対戦チーム選択",
    exportTitle: "データ出力",
    pushTitle: "プッシュ通知",
    lbTitle: "予測ランキング",
    arenaTitle: "ベッティングアリーナ",
    arenaPlaceholder: "プレイヤー名",
    arenaJoin: "アリーナ参加",
    arenaAIBet: "AI自動ベット",
  }
};

/** 当前语言 */
let currentLang = "zh";

/** 翻译函数 */
function t(key) {
  const dict = LANG[currentLang] || LANG.zh;
  return dict[key] !== undefined ? dict[key] : key;
}

/** 应用语言到页面 */
function applyLanguage(lang) {
  currentLang = lang;

  // 遍历所有 [data-i18n-placeholder] 属性
  document.querySelectorAll("[data-i18n-placeholder]").forEach(el => {
    const key = el.getAttribute("data-i18n-placeholder");
    const text = t(key);
    if (text && text !== key) {
      el.placeholder = text;
    }
  });

  // 遍历所有 [data-i18n] 属性
  document.querySelectorAll("[data-i18n]").forEach(el => {
    const key = el.getAttribute("data-i18n");
    const text = t(key);
    if (text && text !== key) {
      // 保留子元素结构（如 <span>）
      if (el.children.length === 0) {
        el.textContent = text;
      } else {
        // 有子元素时，只替换最外层的 text node
        for (const child of el.childNodes) {
          if (child.nodeType === Node.TEXT_NODE && child.textContent.trim()) {
            child.textContent = " " + text + " ";
            break;
          }
        }
      }
    }
  });

  // 更新 title
  document.title = t("title");

  // 更新动态生成的选择框 placeholder
  const selA = document.getElementById("teamASelect");
  const selB = document.getElementById("teamBSelect");
  if (selA && selA.options[0] && selA.options[0].value === "") {
    // 重新渲染选择框
    if (typeof renderTeamSelects === "function") {
      renderTeamSelects();
    }
  }

  // 更新语言按钮状态
  document.querySelectorAll(".lang-btn").forEach(btn => {
    btn.classList.toggle("active", btn.getAttribute("data-lang") === lang);
  });

  // 保存偏好
  try {
    localStorage.setItem("wc2026_lang", lang);
  } catch (e) {}
}

/** 初始化语言 */
function initLanguage() {
  try {
    const saved = localStorage.getItem("wc2026_lang");
    if (saved && LANG[saved]) {
      currentLang = saved;
    }
  } catch (e) {}
  applyLanguage(currentLang);
}

// DOM ready
document.addEventListener("DOMContentLoaded", () => {
  initLanguage();
});
