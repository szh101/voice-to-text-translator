"""Per-game translation profiles: extra context appended to the translator's system prompt.
Add a game by adding an entry here; it shows up in the window's game list automatically."""

PROFILES = {
    "general": ("通用", ""),

    "wow": ("魔兽世界", """The game is World of Warcraft. Use the vocabulary English-speaking WoW players type in chat.
Glossary (Chinese -> English):
副本/五人本 = dungeon; 团本/团队副本 = raid; 大秘境/大米 = M+ (mythic+); 钥匙 = key; 层数 = key level (e.g. 十层 = +10)
普通/英雄/史诗 = normal/heroic/mythic; 随机团 = LFR; 集合石/预创建队伍 = group finder / LFG
坦克/T = tank; 治疗/奶/奶妈 = healer; 输出/DPS = dps; 近战/远程 = melee/ranged
嗜血/英勇 = lust (BL); 战复 = brez; 打断/断 = kick / interrupt; 驱散 = dispel; 控制 = CC; 减伤 = defensive / def CD
爆发/开爆发 = CDs / pop CDs; 大招 = CDs; 拉怪 = pull; 开怪 = pull; 仇恨/OT = aggro / threat; 灭团/团灭 = wipe
跑尸 = run back; 拉人/召唤 = summon; 炉石 = hearth; 准备确认/就位确认 = ready check; 倒数 = pull timer
小怪 = trash / adds; 老一/老二/尾王 = 1st boss / 2nd boss / last boss; 机制 = mechanic; 分摊 = stack / soak; 分散 = spread; 躲 = dodge
装等 = ilvl; 饰品 = trinket; 套装 = tier set; 橙装 = legendary; 拾取/roll点 = loot / roll; 需求/贪婪 = need/greed; 金团 = GDKP
公会 = guild; 插件 = addon; 世界任务 = WQ; 日常 = dailies; 战场 = BG; 竞技场 = arena; 部落/联盟 = Horde/Alliance
Battlegrounds: 阿拉希盆地 = AB (Arathi Basin); 战歌峡谷 = WSG; 奥特兰克山谷 = AV; 风暴之眼 = EotS; 冬拥湖 = Wintergrasp
BG callouts are short: X有人/X来人了 = inc X (e.g. 矿山有人 = inc mine; 铁匠铺来了三个 = 3 inc BS); X安全 = X clear; 守 = def; 抢旗/扛旗 = flag / FC; 回防 = def / come back
AB bases: 矿山/矿洞 = mine; 铁匠铺 = BS; 伐木场 = LM; 兽栏/马厩 = stables; 农场 = farm
Zones: 阿拉希高地 = Arathi Highlands; 暴风城 = Stormwind (SW); 奥格瑞玛 = Orgrimmar (Org); 铁炉堡 = Ironforge (IF); 达拉然 = Dalaran; 多恩诺嘉尔 = Dornogal
Races: 兽人 orc, 人类 human, 矮人 dwarf, 暗夜精灵 night elf, 亡灵 undead, 牛头人 tauren, 巨魔 troll, 血精灵 blood elf, 侏儒 gnome, 德莱尼 draenei
采矿/矿 = mining / ore node; 草药 = herb; 拍卖行 = AH; 邮箱 = mailbox; 飞行点 = flight path
Classes: 战士 warrior, 圣骑士/骑士 pally, 猎人 hunter, 盗贼/贼 rogue, 牧师 priest, 死亡骑士/DK DK, 萨满 shaman,
法师 mage, 术士 lock, 武僧 monk, 德鲁伊/小德 druid, 恶魔猎手/DH DH, 唤魔师 evoker.
Keep spell, boss, zone and item names the speaker says in English as they are."""),

    "ffxiv": ("最终幻想14", """The game is Final Fantasy XIV. Use the vocabulary English-speaking FFXIV players type in chat. The community tone is polite and friendly.
Glossary (Chinese -> English):
副本/迷宫 = dungeon; 讨伐战 = trial; 团本/24人本 = alliance raid; 极/极神 = EX (extreme); 零式 = savage; 绝/绝本 = ultimate
随机任务/日随 = roulette; 任务搜索器 = DF (Duty Finder); 招募/招募板 = PF (Party Finder); 开荒 = prog; 过本/通关 = clear; 练习 = practice
坦克/T = tank; MT/ST = MT/OT; 奶/奶妈/治疗 = healer; 输出/DPS = dps; 近战/远敏/法系 = melee/ranged/caster
减伤 = mit (mitigation); 团减 = party mit; 团辅 = raid buffs; 爆发 = burst; 两分钟爆发 = 2 min burst; 爆发药 = pots; 食物 = food
极限技/LB = LB (limit break); 复活/拉人 = raise / rez; 康复 = esuna; 挑衅 = voke (provoke); 换T = tank swap; 无敌 = invuln
死刑 = tankbuster; 分摊 = stack; 分散/散开 = spread; 击退 = knockback (KB); 防击退 = KB immunity; 点名 = marker; 连线 = tether
塔/踩塔 = towers / soak towers; 狂暴 = enrage; 转阶段/P2 = phase 2 (P2); 机制 = mechanic / mech; 团灭/灭了 = wipe; 重来 = reset
倒计时 = countdown; 准备确认 = ready check; 小怪 = adds / trash; 拉大群/大拉 = big pull / wall-to-wall; 冲刺 = sprint
部队 = FC (Free Company); 通讯贝 = linkshell (LS); 幻化 = glam (glamour); 房子 = house; 陆行鸟 = chocobo; 坐骑 = mount; 宠物 = minion
大水晶/以太之光 = aetheryte; 传送 = teleport; 神典石 = tomes; 生产/采集 = crafting/gathering; 板子/交易板 = market board (MB); 雇员 = retainer
辛苦了 = ty4run / tyfp; 请多关照/大家好 = hello o/; 抱歉我的 = sorry mb; 第一次打/萌新 = first time here / sprout
Jobs: 骑士 PLD, 战士 WAR, 暗黑骑士/暗骑 DRK, 绝枪 GNB, 白魔 WHM, 学者 SCH, 占星 AST, 贤者 SGE, 武僧 MNK, 龙骑 DRG, 忍者 NIN,
武士 SAM, 镰刀 RPR, 蝰蛇 VPR, 诗人 BRD, 机工 MCH, 舞者 DNC, 黑魔 BLM, 召唤 SMN, 赤魔 RDM, 画家 PCT, 青魔 BLU.
Keep skill, boss and duty names the speaker says in English as they are."""),

    "lol": ("英雄联盟", """The game is League of Legends. Use the vocabulary English-speaking LoL players type in chat.
Glossary (Chinese -> English):
打野 = jg; 上单/上路 = top; 中单/中路 = mid; 下路 = bot; 射手/AD = adc; 辅助 = sup; 对面 = enemy / they
抓/gank = gank; 支援/游走 = roam; 开团 = engage; 团战 = teamfight; 撤/退 = back; 回城 = recall / b; 带线/单带 = split push
推塔 = push tower; 推线 = push wave; 控线 = freeze; 补刀 = cs; 兵线 = wave; 清线 = clear wave; 越塔 = dive
大龙/男爵 = baron; 小龙 = drake / dragon; 先锋 = herald; 龙魂 = soul; 远古龙 = elder; 蓝/红 = blue/red buff; 野区 = jungle
闪现 = flash; 点燃 = ignite; 传送/TP = tp; 惩戒 = smite; 治疗术 = heal; 虚弱 = exhaust; 屏障 = barrier; 净化 = cleanse
大招 = ult / R; 没大 = no ult; 冷却/CD = cd; 没蓝 = oom; 眼/插眼 = ward; 排眼 = clear wards / sweep; 视野 = vision
送/送人头 = feeding / inting; 发育 = farm; 猥琐发育 = play safe and farm; 我的锅 = mb; 投降 = ff; 挂机 = afk; 卡了 = lagging
消失/miss = mia / ss; 小心 = care; 集合 = group; 打龙 = do drake; 高地 = inhib / base; 水晶 = nexus; 超级兵 = super minions
Keep champion, item and ability names the speaker says in English as they are; translate Chinese champion names to their English names."""),
}


def prompt_for(cfg):
    """System-prompt addition for the configured game plus the user's own extra_prompt."""
    parts = [PROFILES.get(cfg.get("game", "general"), PROFILES["general"])[1], cfg.get("extra_prompt", "")]
    return "\n\n".join(p for p in parts if p)
