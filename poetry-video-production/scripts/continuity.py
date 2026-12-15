#!/usr/bin/env python3
"""Shared continuity-bible logic for keyframes, I2V prompts and QA.

One episode-level `continuity_bible.json` (template: shared/assets/continuity-bible-template.json) is the single
source of truth for everything that must not change at a cut: characters (+ costume states), props,
vehicles, creatures, set dressing, and scenes (set geography, time of day, weather, light, screen
direction). The keyframe spec references it; shots declare WHAT is in frame by id instead of
re-describing it in free text, so every shot receives byte-identical descriptions plus the same
reference images (character sheet, item sheet, approved scene master).

Used by:
  gen_qwen21_keyframes.py  -> compose_keyframe_prompt(), shot_reference_plan(), lint()
  gen_ltx2_i2v.py          -> i2v_clause()
  check_consistency.py     -> lint(), continuity sheets
"""
from __future__ import annotations

import json
import re
import sys
from collections import Counter
from pathlib import Path
from typing import Any

ITEM_KINDS = {"prop", "vehicle", "creature", "costume", "set_dressing"}
SHEET_KINDS = {"prop", "vehicle", "creature", "set_dressing"}  # drawn on the item sheet; costumes live on the char sheet
SCENE_ENV_FIELDS = ("time_of_day", "weather", "light")
SCENE_STATE_FIELDS = SCENE_ENV_FIELDS + ("palette",)
STYLE_PREFIX = "Light Chaser theatrical stylized 3D Guofeng animated feature film still"
CHAR_STYLE_PREFIX = (
    "Pixar / Light Chaser theatrical stylized 3D Guofeng animated feature film still, "
    "stylized 5.5-6.4 head animated proportions tailored to the character's age and build, "
    "simplified smooth sculpted 3D facial planes, "
    "large open clearly rounded expressive animated eyes with thick sculpted eyelids and generous vertical eye opening "
    "(preserving round eye anatomy while allowing natural gaze shifts and subtle emotional brow and eyelid acting), "
    "hair grouped into broad sculpted masses, warm matte porcelain-clay skin with continuous soft 3D volume wrapping across the character's distinct sculpted facial structure"
)
# Locks are injected verbatim into LTX I2V prompts, so they must obey the I2V prompt discipline
# (motion-and-layout.md): no overlay/hardware words and no negated nouns (they bleed in at CFG 1.0).
I2V_BANNED_WORDS = ("text", "calligraphy", "title", "seal", "blank", "margin", "camera", "tripod", "watermark")
NEGATION_RE = re.compile(r"\b(no|without|not|never)\s+[a-z]", re.IGNORECASE)
MIN_LOCK_CHARS = 25
WOODEN_FOOTWEAR = re.compile(
    r"木屐|下駄|屐[齿齒]|木底(?:鞋|履)|鞋底[^。，,.\n]{0,14}木[齿齒]"
    r"|\b(?:clogs?|geta|wooden[ -]+(?:shoes?|sandals?|soles?)"
    r"|wood(?:en)?[ -]soled[ -]+(?:shoes?|boots?|sandals?|footwear))\b",
    re.IGNORECASE,
)
REALISTIC_STYLE_TRIGGERS = re.compile(
    r"真人写实|实拍照片|写实游戏|次[世时]代(?:写实)?|毛孔细节|写实皮肤|写实人脸|写实古装|写实肌理"
    r"|游戏\s*CG|网游捏脸|古装\s*CG|仙侠\s*CG|国风\s*CG|唯美\s*CG|蜡像皮肤|细碎胡茬"
    r"|根根分明的(?:发丝|胡须)|扫描(?:人脸|皮肤)|照片微距|实拍微距"
    r"|\b(?:PBR[- ]?skin|scanned[- ]?(?:face|skin)|strand[- ]by[- ]strand[- ](?:hair|beard)|individual[- ]+(?:hair|beard)[- ]+strands?)\b"
    r"|\b(?:photorealistic|photo[- ]?realistic|photoreal|hyper[- ]?realistic|ultra[- ]?realistic"
    r"|semi[- ]?realistic|live[- ]?action|dslr|photograph(?:y|ic)?|real[- ]?human"
    r"|human[- ]?actor|unreal[- ]?engine|ue[45]|metahuman|game[- ]?cg|wuxia[- ]?game|3d[- ]?game|cinematic[- ]?cg"
    r"|octane[- ]?render|arnold[- ]?render|v-?ray|real[- ]?cloth[- ]?folds|realistic[- ]?anatomy"
    r"|skin[- ]?(?:pores|roughness)|weathered[- ]?skin|realistic[- ]?(?:skin|face|jaw|eyes|beard|hair|proportions)"
    r"|7(?:\.0|\.5)?[- ]?head|8[- ]?head)\b",
    re.IGNORECASE,
)
FLAT_CHARACTER_RENDERING = re.compile(
    r"(?:颜料|平涂色块|硬边色块)(?:塑出|画出|拼出|拼成)(?:一[张个颗])?(?:脸|人脸|头|五官)"
    r"|(?:脸部|人脸|五官|面部)(?:用|以|采用)(?:硬边色块|平涂色块|矢量平涂)"
    r"|\bflat[- ](?:vector|gouache|cel[- ]shaded)[- ](?:face|portrait|character)\b",
    re.IGNORECASE,
)
EERIE_IMAGERY_TRIGGERS = re.compile(
    r"阴森(?:森)?|阴气(?:森森|逼人|弥漫)?|阴风(?:惨惨|阵阵|呼啸|森森)?|阴惨|阴鸷|阴恻恻|阴魂|阴间|阴曹"
    r"|阴(?:冷|暗|沉)(?:诡异|恐怖)|阴郁恐怖"
    r"|幽森|幽魂|幽灵|幽冥|幽鬼|幽绿"
    r"|诡异|瘆人|渗人|毛骨悚然|不寒而栗|寒毛直竖"
    r"|恐怖(?:氛围|感|片|电影|场景|画面|灯光|布光|底光|风格)?|惊悚(?:氛围|感|片|场景|画面)?"
    r"|鬼火|鬼影|鬼魅|鬼气|鬼怪|鬼片|厉鬼|女鬼|闹鬼|孤魂野鬼|百鬼|怨灵|恶灵|亡灵|邪灵|死灵|魔鬼"
    r"|惨绿|鬼火绿|病态绿|诡异绿|惨白|死气沉沉|死鱼眼"
    r"|骷髅|白骨|枯骨|尸骸|尸体|腐尸|僵尸|丧尸|血腥|血淋淋|鲜血淋漓|血手印"
    r"|死黑(?:虚空|背景|暗部)?|漆黑虚空|黑雾弥漫|暗黑(?:恐怖|奇幻|惊悚|风格)|阴间滤镜"
    r"|\b(?:eerie|creepy|spooky|sinister|macabre|ghastly|ghostly|haunted|horror|eldritch"
    r"|nightmarish|morbid|grisly|gruesome|grimdark|jumpscare|ominous|foreboding|unsettling"
    r"|dread[- ]?filled|terrifying)\b"
    r"|\b(?:ghosts?|wraiths?|phantoms?|spect(?:er|re)s?|poltergeists?|banshees?|demons?|demonic"
    r"|undead|zombies?|ghouls?|vampires?|corpses?|cadavers?|skeletons?|will[- ]?o'?[- ]?the[- ]?wisps?)\b"
    r"|\b(?:human|bleached|grinning|floating|piled)[- ]+skulls?\b"
    r"|\bskulls?\b(?![/\-]|\s+(?:shape|structure|silhouette|proportion|anatomy|form|contour|geometry|and\s+jaw))"
    r"|\b(?:bleached|piled|scattered)[- ]+bones?\b"
    r"|\bskeletal[- ]+(?:hands?|fingers?|trees?|branches?|figures?|remains?)\b"
    r"|\b(?:bloody|blood[- ]?(?:soaked|stained)|gore|gory)\b"
    r"|\b(?:sickly|toxic|corpse|putrid|unnatural)[- ]+(?:green|cyan|teal|glow|mist|fog|haze|light(?:ing)?)\b"
    r"|\b(?:corpse[- ]?pale|deathly[- ]?pale|ashen[- ]?corpse|dead[- ]?eyes?|vacant[- ]?staring[- ]?eyes?"
    r"|hollow[- ]?eye[- ]?sockets?|sunken[- ]?dark[- ]?eye[- ]?sockets?)\b"
    r"|\b(?:underlit[- ]?horror|flashlight[- ]?under[- ]?lighting|pitch[- ]?black[- ]?void"
    r"|suffocating[- ]?darkness|oppressive[- ]?darkness|gothic[- ]?horror|dark[- ]?fantasy)\b",
    re.IGNORECASE,
)
SHIFTY_EYE_TRIGGERS = re.compile(
    r"贼眉鼠眼|鼠目(?:寸光)?|三角眼|眯眯眼|眯(?:着|缝|起)?眼|细长(?:眼|眸|丹凤眼)|狭长(?:眼|眸)|吊梢眼|丹凤眼"
    r"|斜眼|斜睨|偷瞄|贼溜溜|贼笑|奸笑|狞笑|狡黠(?:的)?(?:目光|眼神|微笑|笑)|奸猾|鬼祟|小眼睛|豆豆眼"
    r"|\b(?:beady|shifty|sly|cunning|weaselly|rat[- ]?like|fox[- ]?like|slit[- ]?like|squinting|squinty"
    r"|pinched|triangular|narrow(?:ed)?|slanted|slender|upturned)[ -]+(?:eyes?|gaze|glance|stare|squint)\b"
    r"|\b(?:rat[- ]?eyed|beady[- ]?eyed|sly[- ]?eyed|narrow[- ]?eyed|slit[- ]?eyed|fox[- ]?eyed"
    r"|phoenix[- ]?(?:tilted[- ]?)?eyes?|side[- ]?eye|sideways[- ]?(?:glance|glare|smirk|leer)"
    r"|sly[- ]?(?:smirk|grin|smile|glance|look)|cunning[- ]?(?:smirk|grin|smile|look)"
    r"|smirking|sneering|leering|cocked[- ]?(?:eyebrow|brow)|pinched[- ]?(?:eyebrows?|brows?))\b",
    re.IGNORECASE,
)
BLANK_PAPER_RE = re.compile(
    r"白纸|空白(?:信纸|纸张|纸页|书页|信笺|诗笺|笺纸|卷轴|画卷|纸面)"
    r"|无字(?:白纸|信纸|纸张|纸页|书页|信笺|诗笺|笺纸|卷轴|书册)"
    r"|素白纸|纯白纸|一片空白的(?:纸|信|卷|书页)"
    r"|\b(?:(?:blank|empty|unwritten|unmarked)(?:[ -]+(?:white|ivory|cream|pale|clean))?|(?:plain|stark|pure|bare)[ -]+white)"
    r"[ -]+(?:paper|sheets?[ -]+of[ -]+paper|letter(?:[ -]?paper)?|parchment|scroll|pages?|book[ -]+pages?|manuscript|note|stationer?y|epistle)\b",
    re.IGNORECASE,
)
PAPER_MEDIA_RE = re.compile(
    r"信纸|信笺|诗笺|笺纸|家书|书信|尺素|信件|宣纸|纸张|纸页|书页|诗稿|手稿|书卷|诗卷|卷轴|奏折|折子|摊开的书|翻开的书"
    r"|\b(?:(?:cream|ivory|folded|unfolded|aged|xuan|rice|mulberry|letter|writing)[ -]+paper"
    r"|sheets?[ -]+of[ -]+paper|(?:folded|unfolded|family|personal|poet'?s|handwritten)[ -]+letter"
    r"|\bletter\b(?!-spacing)|epistle|manuscript|parchment|stationer?y"
    r"|open[ -]+(?:book|letter|manuscript|folio|volume)|(?:book|manuscript|letter)[ -]+pages?"
    r"|(?:paper|bamboo|silk|hand|poem|poetry|unrolled|open|hanging|calligraphy)[ -]+scrolls?"
    r"|scroll[ -]+of[ -]+(?:paper|silk|verse|poetry)|poem[ -]+sheet)\b",
    re.IGNORECASE,
)
CLOSED_PAPER_RE = re.compile(
    r"封缄|密封|封口|未拆|合上|合拢|卷起|捆扎|信封"
    r"|\b(?:sealed[ -]+envelope|closed[ -]+(?:book|scroll|envelope|letter|volume)|rolled[ -]+(?:up|closed|shut)|tied[ -]+scroll|unopened)\b",
    re.IGNORECASE,
)
WRITTEN_INK_RE = re.compile(
    r"墨迹|字迹|笔迹|行书|楷书|草书|小楷|行草|竖排|题字|诗行|墨字|手书|印字|雕版|乌丝栏|朱丝栏|落墨|写满|密密麻麻的字|书法|墨痕"
    r"|\b(?:ink(?:ed)?|handwrit(?:ten|ing)|brushwork|brush[ -]?strokes?|written|inscribed|calligraph(?:y|ic)"
    r"|vertical[ -]+columns?|ruled[ -]+(?:lines?|columns?|borders?)|dark[ -]?ink|printed[ -]+(?:lines?|columns?|characters?)"
    r"|chinese[ -]+(?:characters?|script|strokes?)|verse[ -]+lines?|script[ -]+columns?)\b",
    re.IGNORECASE,
)
DIEGETIC_PAPER_INK_CUE = (
    "Every visible physical letter, sheet of paper, unrolled scroll or open book page in the scene is warm ivory "
    "handmade Xuan paper with subtle fiber grain, natural fold creases or faint traditional ruled column lines "
    "running strictly parallel to the book spine, visibly filled with vertical columns of refined dark-ink Chinese "
    "brush handwriting with varied brushstroke weight oriented upright exclusively to the in-world reader's "
    "eye-line and physical page perspective (with column tops toward the reader's top edge and bottoms toward "
    "the reader's body, so pages seen across a desk from the opposite side naturally appear upside-down to the camera)."
)
PLAIN_ATTIRE_RE = re.compile(
    r"朴素|简朴|素朴|素面|素衣|素袍|素裙|素衫|素布|素色(?:布袍|布衣|长袍|长裙|衣衫|儒衫)"
    r"|普通(?:布袍|布衣|长袍|长裙|衣衫)|无纹|无饰|不施装饰|单调(?:布衣|素衣)|灰布(?:袍|衣|衫)"
    r"|\b(?:plain|simple|austere|drab|featureless|monochrome|undecorated|unadorned|spartan|homely)"
    r"(?:[ -]+(?:grey|gray|brown|beige|tan|blue|indigo|white|black|green|dark|pale|muted|cotton|linen|cloth|hemp|silk|wool)){0,2}"
    r"[ -]+(?:robe|tunic|gown|dress|skirt|garment|attire|outfit|clothes|jacket|hanfu|ruqun|beizi|belt|sash|cloth)\b"
    r"|\b(?:undecorated|unadorned|bare)[ -]+(?:hair|hairstyle|bun|chignon|collar|cuffs?|sleeves?|hem|robe|dress|skirt|tunic)\b",
    re.IGNORECASE,
)
PLAIN_ROLE_OK_RE = re.compile(
    r"农|渔|樵|耕|牧|舟子|艄公|船夫|田园|村|贫|隐士|劳作|丧|孝|病|寝|睡|尼|姑|道姑|女冠|出家|僧|和尚|道士|比丘"
    r"|\b(?:farmer|peasant|villager|fisherman|fisher|boatman|oarsman|ferryman|woodcutter|shepherd|herdboy"
    r"|plou?ghman|labou?rer|rural|agrarian|rustic|beggar|hermit|mourning|bereaved|sleeping|bedside|ill|sick"
    r"|nun|monk|monastic|daoist|buddhist)\b",
    re.IGNORECASE,
)
VERSE_PLAIN_CLOTH_RE = re.compile(
    r"布衣|布袍|粗布|短褐|素衣|素服|蓑衣|葛衣|麻衣|芒鞋|箬笠|白衣|缁衣|緇衣|青布"
)
COSTUME_TEXTILE_CRAFT_RE = re.compile(
    r"丝|绸|绫|罗|纱|锦|缎|绣|刺绣|暗纹|提花|织锦|织金|云纹|团花|花纹|滚边|缘边|镶边|绣边"
    r"|夹袄|褙子|披帛|中衣|护领|叠领|双层|里衬|褶裙|百褶|马面裙|华服|朝服|官袍|圆领袍|襕衫|道袍|直裰|鹤氅|大氅|明光铠|铠甲|甲胄|貂裘|狐裘|织纹"
    r"|\b(?:silk|satin|damask|brocade|jacquard|gauze|luo|embroider(?:ed|y)|woven[- ]?(?:pattern|motif|floral|cloud|trim)"
    r"|trim(?:med)?|piped|piping|border(?:ed)?|lining|layered|contrasting|pleated|pibo|shawl|beizi|ruqun"
    r"|yuanlingpao|gongfu|lanshan|daopao|zhiduo|hechang|armor|armour|lamellar|fur[- ]?(?:lined|trimmed|coat)|velvet)\b",
    re.IGNORECASE,
)
COSTUME_ORNAMENT_DETAIL_RE = re.compile(
    r"玉|金|银|珠|翠|步摇|簪|钗|梳|篦|冠|幞头|幅巾|东坡巾|乌纱|抹额|耳坠|耳饰|耳环|发带"
    r"|革带|玉带|蹀躞|金扣|玉扣|帽正|玉佩|宫绦|禁步|香囊|鱼袋|络子|流苏|佩剑|折扇|花钿|云头|绣花鞋|绣履|官靴|马靴|朝靴|头盔|兜鍪"
    r"|暗纹|提花|织锦|刺绣|绣边|滚边|缘边"
    r"|\b(?:jade|gold|gilt|gilded|silver|pearl|amber|coral|kingfisher|enamel|tortoiseshell|clasp|buckle|pendant"
    r"|tassel|sachet|pouch|brocade[- ]?(?:sash|belt|trim|border)|silk[- ]?(?:sash|ribbon|belt)|leather[- ]?(?:official[- ]?)?belt"
    r"|official[- ]?belt|girdle|diexie|gedai|jinbu|hairpin|hair[- ]?pin|comb|buyao|zanhua|huadian|crown|diadem"
    r"|futou|fujin|dongpojin|wushamao|helmet|doumou|earrings?|ear[- ]?drops?|ornament|ornaments"
    r"|embroider(?:ed|y)|damask|jacquard|cloud[- ]?toe|court[- ]?boots?|riding[- ]?boots?|sword|scabbard|folding[- ]?fan)\b",
    re.IGNORECASE,
)
VEHICLE_OCCUPANT_RE = re.compile(
    r"船夫|艄公|舟子|船家|渔翁|渔夫|摇橹|划桨|撑篙|掌舵|乘客|旅人|游子|故人|友人|诗人|士人|车夫|轿夫|骑手|骑士|马夫|人影|身影|立于船头|坐于船舱"
    r"|\b(?:boatman|boatmen|oarsman|oarsmen|helmsman|ferryman|sailor|sailors|crew|row(?:er|ing)"
    r"|scull(?:er|ing)|paddl(?:er|ing)|poling|steer(?:er|ing)|driver|coachman|charioteer|rider"
    r"|horseman|groom|bearer|bearers|travel(?:l)?er|scholar|poet|friend"
    r"|passengers?(?!\s+(?:boat|ship|vessel|sailboat|craft|skiff|ferry|carriage|cart))"
    r"|figure|figures|silhouette|aboard|on[ -]?board|seated[ -]?(?:in|under|on)[ -]?the"
    r"|standing[ -]?(?:at|on)[ -]?the[ -]?(?:bow|stern|deck|prow))\b",
    re.IGNORECASE,
)
MULTI_PERSON_NEG_RE = re.compile(r"\b(?:two\s+people|multiple\s+characters|extra\s+people|crowd)\b", re.IGNORECASE)
PEASANT_ATTIRE_RE = re.compile(
    r"农夫|农妇|村妇|庄稼[汉人]|粗麻|粗布衣|麻布衣|补丁衣|破旧(?:粗布|麻衣)"
    r"|\b(?:peasant|farmer|farmhand|villager|burlap|homespun|coarse[ -]+(?:hemp|linen)"
    r"|rough[ -]+(?:hemp|linen)|ragged|tattered[ -]+(?:tunic|robe|clothes))\b",
    re.IGNORECASE,
)
RURAL_ROLE_RE = re.compile(
    r"农|渔|樵|耕|牧|舟子|艄公|船夫|田园|村|贫|隐士|劳作"
    r"|\b(?:farmer|peasant|villager|fisherman|fisher|boatman|oarsman|ferryman"
    r"|woodcutter|shepherd|herdboy|plou?ghman|labou?rer|rural|agrarian|rustic|beggar|hermit)\b",
    re.IGNORECASE,
)
PLAIN_MENS_FOOTWEAR_RE = re.compile(
    r"男(?:鞋|履|式布鞋|靴)|(?:素|普通)?黑(?:色)?布鞋"
    r"|\b(?:men'?s[ -]+(?:cloth[ -]+)?(?:shoes?|boots?|footwear)"
    r"|(?:plain|simple)[ -]+(?:black[ -]+)?cloth[ -]+shoes?|black[ -]+cloth[ -]+shoes?)\b",
    re.IGNORECASE,
)
FEMALE_HAIR_ORNAMENT_RE = re.compile(
    r"簪|钗|篦|梳|步摇|珠翠|珍珠|珠花|簪花|花钿|发带|抹额|帷帽|耳坠|耳饰|头饰|玉钗|银梳|金钗|点翠|冠"
    r"|\b(?:hairpin|hair[ -]?pin|pins?|comb|combs|buyao|zanhua|huadian|mo'?e|weimao|fujin"
    r"|flower|flowers|floral|blossom|blossoms|peony|plum|osmanthus|lotus|willow"
    r"|ribbon|ribbons|ornament|ornaments|pearl|pearls|jade|silver|gold|gilt|coral|amber|tortoiseshell"
    r"|crown|diadem|headpiece|headwear|earring|earrings|ear[ -]?drops?|veil)\b",
    re.IGNORECASE,
)
UNADORNED_FEMALE_OK_RE = re.compile(
    r"丧|孝|病|寝|睡|尼|姑|道姑|女冠|出家|农|村|渔|樵|贫"
    r"|\b(?:mourning|bereaved|sleeping|bedside|ill|sick|nun|monastic|daoist|buddhist|farmer|peasant|villager|laborer|labourer|beggar)\b",
    re.IGNORECASE,
)
UNADORNED_STATE_RE = re.compile(
    r"丧|孝|病|寝|睡|\b(?:mourning|bereaved|sleeping|bedside|ill|sick|undressed)\b",
    re.IGNORECASE,
)
FACIAL_GEOMETRY_RE = re.compile(
    r"方颌|方脸|长脸|瘦削|清癯|瓜子脸|鹅蛋脸|圆脸|尖下巴|下颌|高颧|颧骨|眉弓|剑眉|柳叶眉|浓眉|细眉|大圆眼|圆润大眼|杏眼|圆眼|眼尾|鹰钩鼻|直鼻|挺鼻|鼻梁|鼻尖|薄唇|厚唇|胡须|长须|短须|无须|山羊须|络腮|霜白"
    r"|\b(?:oval|round(?:ed)?|gaunt|elongated|narrow|square|angular|heart[- ]shaped|pointed|tapered|slender|broad|fuller)[ -]+(?:face|jaw|chin|cheeks?|cheekbones?|brow|nose)"
    r"|\b(?:jawline|cheekbones?|brow[ -]?ridge|eyebrows?|brows?|round(?:ed)?[ -]?eyes?|open[ -]?round(?:ed)?[ -]?eyes?|almond[ -]?eyes?|aquiline|nose[ -]?bridge|clean[- ]shaven|goatee|mustache|moustache|beard|frost[- ]streaked)\b",
    re.IGNORECASE,
)
WATERWAY_RE = re.compile(
    r"小溪|溪水|溪流|浅溪|河流|小河|长河|大江|江水|江面|河道|水道|沟渠|清泉|流泉|流水"
    r"|\b(?:river|creek|stream|brook|canal|waterway|rivulet|estuary|tributary|riverbed)\b",
    re.IGNORECASE,
)
WATERWAY_FLOW_RE = re.compile(
    r"流向|流入|流出|穿[过越行]|流经|汇入|通向|贯通|连贯|从.{1,16}[向到至].{1,16}(?:流|出|延|伸)"
    r"|自.{1,16}[向到至].{1,16}(?:流|出|延|伸)"
    r"|\b(?:flows?|flowing|runs?|running|winds|winding|curves?|curving|enters?|entering|exits?|exiting"
    r"|continues?|continuing|passes?|passing|stretches?|stretching|downstream|upstream"
    r"|edge[- ]to[- ]edge|bank[- ]to[- ]bank|unbroken|continuous(?:ly)?)\b",
    re.IGNORECASE,
)
BRIDGE_OR_WATER_RE = re.compile(
    r"小桥|木桥|木板桥|石桥|拱桥|桥墩|小溪|溪水|溪流|浅溪|河流|小河|江水|河道|水道|流水"
    r"|\b(?:bridge|footbridge|plank[- ]?bridge|river|creek|stream|brook|canal|waterway|rivulet)\b",
    re.IGNORECASE,
)
SCENE_HYDROLOGY_CUE = (
    "Physical geography and hydrology continuity: every river, creek or stream flows unbroken along a continuous "
    "water channel from its upstream entry edge through the valley and exits cleanly past the opposite frame edge; "
    "every bridge rests on grounded stone or timber piers spanning bank-to-bank directly over continuous flowing "
    "water; every fixed landmark (trees, cottages, walls, road embankments and mountain skyline peaks) preserves "
    "its exact relative left-right and near-far map placement and count."
)


def spatial_map_text(scene: dict) -> str:
    """Flatten optional scene spatial_map (string or dict of topology clauses) into one clean string."""
    raw = scene.get("spatial_map")
    if isinstance(raw, str):
        return raw.strip()
    if isinstance(raw, dict):
        parts = []
        for k, v in raw.items():
            if isinstance(v, str) and v.strip():
                parts.append(f"{k}: {v.strip().rstrip('. ')}")
            elif isinstance(v, list):
                joined = ", ".join(str(x).strip() for x in v if str(x).strip())
                if joined:
                    parts.append(f"{k}: {joined}")
        return "; ".join(parts)
    return ""


def scene_geography_block(shot: dict, bible: dict, *, extra_text: str = "") -> str:
    """Authoritative set lock, spatial topology, active scene_state env, and hydrology cue for image jobs."""
    sid = shot.get("scene")
    scenes = bible.get("scenes") or {}
    if not sid or sid not in scenes:
        return ""
    sc = scenes[sid]
    state_id = shot.get("scene_state") or "default"
    env = scene_env(bible, sid, state_id)
    parts: list[str] = []
    lock = str(sc.get("lock") or "").strip().rstrip(". ")
    if lock:
        parts.append(f"Set geography lock ({sid}): {lock}")
    smap = spatial_map_text(sc).rstrip(". ")
    if smap:
        parts.append(f"Spatial map & fixed landmark topology: {smap}")
    sdir = str(sc.get("screen_direction") or "").strip().rstrip(". ")
    if sdir:
        parts.append(f"Axis & environmental flow: {sdir}")
    env_bits = [f"{k}={env[k].strip()}" for k in SCENE_STATE_FIELDS if str(env.get(k) or "").strip()]
    if env_bits:
        parts.append(f"Atmosphere & lighting ({state_id}): " + "; ".join(env_bits))
    combined = " ".join([lock, smap, sdir, extra_text])
    if BRIDGE_OR_WATER_RE.search(combined):
        parts.append(SCENE_HYDROLOGY_CUE)
    return ". ".join(p.rstrip(". ") for p in parts if p)


def footwear_issues(where: str, positive_visual_text: str) -> list[str]:
    match = WOODEN_FOOTWEAR.search(positive_visual_text)
    if match:
        return [
            f"{where}: prohibited footwear '{match.group()}'; describe gender- and role-appropriate continuous-sole "
            "period footwear (e.g. men's stitched cloth lü or soft leather boots; women's slender embroidered silk "
            "slippers or upturned cloud-toe shoes)"
        ]
    return []


def character_style_issues(where: str, positive_visual_text: str, *, character: bool = False) -> list[str]:
    match = REALISTIC_STYLE_TRIGGERS.search(positive_visual_text)
    if match:
        return [
            f"{where}: realism/game-CG trigger '{match.group()}' (even negated words bleed in at CFG 1.0); "
            "describe positive stylized 3D animated film sculpting instead (5.5-6.4 head proportions, "
            "simplified smooth facial planes, softly enlarged animated eyes, matte porcelain-clay skin)"
        ]
    if character:
        flat = FLAT_CHARACTER_RENDERING.search(positive_visual_text)
        if flat:
            return [f"{where}: '{flat.group()}' directs the character toward flat illustration. "
                    "Describe facial volume and light wrapping around the lids, nose or cheek."]
        shape = r"(?:simplified|sculpted|expressive|grouped|exaggerated|graphic).{0,35}(?:face|facial|plane|brow|eye|hair|silhouette|shape)|概括|块面|眉眼|成组|剪影"
        surface = r"\bmatte\b|broad (?:light|shadow|shapes of light)|哑光|大色块|明暗块|大块明暗"
        if not (re.search(shape, positive_visual_text, re.I) and re.search(surface, positive_visual_text, re.I)):
            return [f"{where}: character prompts need visible animated shape and surface cues "
                    "(for example simplified facial planes, grouped hair and warm matte skin)"]
    return []


def eerie_imagery_issues(where: str, positive_visual_text: str) -> list[str]:
    match = EERIE_IMAGERY_TRIGGERS.search(positive_visual_text)
    if match:
        return [
            f"{where}: eerie/horror imagery trigger '{match.group()}' is prohibited (even negated words bleed in at "
            "CFG 1.0); describe clear, breathable, humane poetic lighting and atmosphere instead (e.g. luminous "
            "moonlit indigo mist, soft overcast silver-jade daylight, or warm amber lantern glow with readable faces)"
        ]
    return []


def eye_style_issues(where: str, positive_visual_text: str) -> list[str]:
    match = SHIFTY_EYE_TRIGGERS.search(positive_visual_text)
    if match:
        return [
            f"{where}: prohibited shifty/narrow/sly eye cue '{match.group()}' (贼眉鼠眼 is banned); "
            "use large, open, clearly rounded animated eyes with centered dark luminous irises, relaxed natural "
            "eyebrows, and a frank warm dignified gaze (圆眼睛为准)"
        ]
    return []


def blank_paper_issues(where: str, positive_visual_text: str) -> list[str]:
    match = BLANK_PAPER_RE.search(positive_visual_text)
    if match:
        return [
            f"{where}: prohibited blank-paper cue '{match.group()}' (纸张/信件不得是白纸); describe warm ivory "
            "handmade Xuan paper with subtle fiber grain, fold creases or ruled column borders visibly filled with "
            "vertical columns of refined dark-ink Chinese brush handwriting"
        ]
    return []


def needs_diegetic_ink_cue(text: str) -> bool:
    return bool(PAPER_MEDIA_RE.search(text) and not CLOSED_PAPER_RE.search(text))


def allows_plain_attire(ch: dict | None, state_id: str = "default", bible: dict | None = None, *, cid: str | None = None) -> bool:
    if not isinstance(ch, dict):
        return False
    if ch.get("plain_attire_ok") is True:
        return True
    role_context = " ".join(str(ch.get(k) or "") for k in ("role", "label"))
    if PLAIN_ROLE_OK_RE.search(role_context) or UNADORNED_STATE_RE.search(str(state_id or "")):
        return True
    if bible and cid:
        for cue in bible.get("wardrobe_readings") or []:
            if (
                isinstance(cue, dict)
                and cue.get("character") == cid
                and cue.get("state", "default") == state_id
                and VERSE_PLAIN_CLOTH_RE.search(str(cue.get("quote") or ""))
            ):
                return True
    return False


def animated_character_prompt(body: str) -> str:
    return body if CHAR_STYLE_PREFIX in body else f"{CHAR_STYLE_PREFIX}. {body}"


# ---------------------------------------------------------------- loading

def load_json(path: str | Path) -> dict[str, Any]:
    return json.loads(Path(path).read_text(encoding="utf-8-sig"))


def resolve_path(base: Path, value: str | None) -> Path | None:
    if not value:
        return None
    p = Path(value)
    return p if p.is_absolute() else (base / p)


def load_spec_and_bible(spec_path: str | Path, bible_override: str | Path | None = None):
    """Return (spec, bible | None, bible_path | None). Relative bible paths resolve from the spec's folder."""
    spec_path = Path(spec_path)
    spec = load_json(spec_path)
    for shot in spec.get("shots", []):
        named_cast = shot.get("characters") or shot.get("character")
        if named_cast and shot.get("use_char") is False:
            raise ValueError(f"{shot.get('key')}: listed characters conflict with use_char=false")
        shot.setdefault("use_char", bool(named_cast or spec.get("char_sheet")))
    ref = bible_override or spec.get("continuity_bible")
    if not ref:
        return spec, None, None
    bible_path = resolve_path(spec_path.parent, str(ref))
    return spec, load_json(bible_path), bible_path


def load_checked_spec(spec_path, bible_override=None, *, episode=None):
    """Check actual episode inputs before planning or generation, including --skip-lint."""
    spec, bible, bible_path = load_spec_and_bible(spec_path, bible_override)
    shared = str(Path(__file__).resolve().parents[2] / "shared" / "scripts")
    if shared not in sys.path:
        sys.path.insert(0, shared)
    from scene_context import check_workspace

    check_workspace(episode or Path(spec_path).parent, spec, bible)
    return spec, bible, bible_path


def bible_file(bible: dict, bible_path: Path | None, value: str | None) -> Path | None:
    """Resolve a path stored inside the bible (relative to the bible file)."""
    base = bible_path.parent if bible_path else Path(".")
    return resolve_path(base, value)


# ---------------------------------------------------------------- shot helpers

def uses_continuity(shot: dict, bible: dict | None) -> bool:
    return bible is not None and shot.get("continuity", True) is not False


def shot_characters(shot: dict, bible: dict) -> list[str]:
    """Characters in frame. Explicit `characters` list wins; otherwise use_char=true means the bible's
    only character (or `poet`)."""
    if not shot.get("use_char", False):
        return []
    if shot.get("characters"):
        return list(shot["characters"])
    if shot.get("character"):
        return [shot["character"]]
    chars = list((bible.get("characters") or {}).keys())
    if len(chars) == 1:
        return chars
    return ["poet"] if "poet" in chars else chars[:1]


def char_state_id(shot: dict, cid: str) -> str:
    st = shot.get("char_state", "default")
    if isinstance(st, dict):
        return st.get(cid, "default")
    return st or "default"


def _state_def(states: dict | None, sid: str) -> dict:
    raw = (states or {}).get(sid, "")
    if isinstance(raw, str):
        return {"text": raw, "removes": [], "adds": []}
    return {"text": raw.get("text", ""), "removes": list(raw.get("removes", [])), "adds": list(raw.get("adds", []))}


def scene_env(bible: dict, scene_id: str, state_id: str | None) -> dict[str, str]:
    sc = bible["scenes"][scene_id]
    env = {f: sc.get(f, "") for f in SCENE_STATE_FIELDS}
    if state_id and state_id != "default":
        env.update((sc.get("states") or {}).get(state_id, {}))
    return env


def effective_items(shot: dict, bible: dict) -> list[str]:
    """Declared items + persistent items owned/worn by characters in frame (minus items their state
    removes, plus items it adds). Auto-including persistent costume pieces and carried props is what
    stops a hat, cape or staff from silently vanishing in the next shot."""
    items = bible.get("items") or {}
    out: list[str] = list(shot.get("items", []))
    for cid in shot_characters(shot, bible):
        st = _state_def((bible["characters"].get(cid) or {}).get("states"), char_state_id(shot, cid))
        for iid, it in items.items():
            if it.get("persistent") and it.get("owner") == cid and iid not in st["removes"] and iid not in out:
                out.append(iid)
        for iid in st["adds"]:
            if iid not in out:
                out.append(iid)
    return out  # an explicitly declared item always stays (e.g. the removed hat lying on the table)


def costume_for_state(bible: dict, cid: str, state_id: str, *, on_camera: bool = False) -> str:
    """Keep a cast sheet's temporary styling out of the recurring garment description."""
    states = bible["characters"][cid].get("states") or {}
    costume = _state_def(states, state_id)["text"].strip()
    state = states.get(state_id)
    if on_camera and isinstance(state, dict) and "sheet_only_pose" in state:
        pose = state["sheet_only_pose"]
        if not isinstance(pose, str) or not pose.strip() or costume.count(pose) != 1:
            raise ValueError(f"{cid}/{state_id}: sheet_only_pose must quote one identifiable clause of the outfit text")
        costume = costume.replace(pose, "", 1).strip()
        if not costume.strip(" .。,，;；"):
            raise ValueError(f"{cid}/{state_id}: keep the garment construction in the on-camera outfit")
    return costume


def _char_text(bible: dict, cid: str, state_id: str) -> str:
    ch = bible["characters"][cid]
    costume = costume_for_state(bible, cid, state_id, on_camera=True)
    label = ch.get("label", cid)
    txt = f"{label}: {ch.get('lock', '').strip()}"
    return f"{txt}; {costume}" if costume else txt


def continuity_clause(shot: dict, bible: dict) -> str:
    """Byte-identical locked descriptions for everything continuity-relevant in this shot."""
    sid = shot["scene"]
    sc = bible["scenes"][sid]
    env = scene_env(bible, sid, shot.get("scene_state"))
    parts = []
    setting = sc.get("lock", "").strip()
    env_txt = ", ".join(env[f].strip() for f in SCENE_ENV_FIELDS if env.get(f, "").strip())
    parts.append(f"setting: {setting}" + (f"; {env_txt}" if env_txt else ""))
    smap = spatial_map_text(sc)
    if smap:
        parts.append(f"spatial map: {smap}")
    if sc.get("screen_direction"):
        parts.append(f"screen direction: {sc['screen_direction'].strip()}")
    for cid in shot_characters(shot, bible):
        parts.append(_char_text(bible, cid, char_state_id(shot, cid)))
    items = bible.get("items") or {}
    locks = []
    for iid in effective_items(shot, bible):
        if iid not in items:
            continue
        it = items[iid]
        lock_txt = it["lock"].strip().rstrip(". ")
        if (
            it.get("kind") == "vehicle"
            and str(it.get("occupants") or "").strip()
            and shot.get("vehicle_state") != "moored_empty"
            and shot.get("vehicle_scale") != "pinpoint"
            and not shot.get("unmanned_ok")
        ):
            lock_txt = f"{lock_txt}, visibly carrying {str(it['occupants']).strip().rstrip('. ')}"
        locks.append(lock_txt)
    if locks:
        parts.append("objects: " + "; ".join(locks))
    return ". ".join(p.rstrip(". ") for p in parts if p)


# ---------------------------------------------------------------- reference images

def item_sheets_for(shot: dict, bible: dict, bible_path: Path | None) -> list[Path]:
    items = bible.get("items") or {}
    sheets: list[Path] = []
    default_sheet = bible_file(bible, bible_path, bible.get("item_sheet"))
    for iid in effective_items(shot, bible):
        it = items.get(iid) or {}
        p = bible_file(bible, bible_path, it.get("sheet")) if it.get("sheet") else (
            default_sheet if it.get("kind") in SHEET_KINDS else None)
        if p is not None and p not in sheets:
            sheets.append(p)
    return sheets


def character_sheet_for(cid: str, bible: dict, bible_path: Path | None, spec_char_sheet: Path | None,
                        state_id: str = "default") -> Path | None:
    ch = (bible.get("characters") or {}).get(cid) or {}
    state = (ch.get("states") or {}).get(state_id)
    variant = state.get("sheet") if isinstance(state, dict) else None
    return bible_file(bible, bible_path, variant or ch.get("sheet")) or spec_char_sheet


def scene_master_key(shot: dict, bible: dict) -> str | None:
    return (bible["scenes"].get(shot["scene"]) or {}).get("master")


def is_female_character(cid: str, bible: dict) -> bool:
    entry = (bible.get("characters") or {}).get(cid) or {}
    gender = str(entry.get("gender") or "").strip().casefold()
    return gender in {"female", "woman", "f", "女", "女性"}


def shot_reference_plan(
    shot: dict,
    bible: dict,
    bible_path: Path | None,
    *,
    style_anchor: Path,
    spec_char_sheet: Path | None,
    keyframes_dir: Path,
    char_style_anchor: Path | None = None,
    char_style_anchor_female: Path | None = None,
) -> list[tuple[Path, str]]:
    """Ordered (path, role) references for one continuity shot.

    master shot  : style anchor, character sheet(s), item sheet(s)
    coverage shot: style anchor, character sheet(s), APPROVED scene master, item sheet(s), ref_shots
    derive=true  : the approved scene master REPLACES the style anchor as image_1 (re-frame the same set;
                   the master already carries the anchor's look) - strongest set/background lock.
    """
    refs: list[tuple[Path, str]] = []
    master = scene_master_key(shot, bible)
    is_master = master == shot["key"]
    master_path = keyframes_dir / f"{master}.jpg" if master else None
    derive = bool(shot.get("derive")) and not is_master and master_path is not None
    if derive:
        refs.append((master_path, "the approved master frame of this scene - keep its exact set, background "
                                  "landmarks, objects, lighting and rendering style, and re-frame it as described"))
    else:
        refs.append((style_anchor, "the film's rendering style, lighting and lens reference"))
    characters = shot_characters(shot, bible)
    if shot.get("use_char") and not characters:
        raise ValueError(f"{shot['key']}: a character shot must identify a character in the bible")
    for cid in characters:
        sheet = character_sheet_for(cid, bible, bible_path, spec_char_sheet, char_state_id(shot, cid))
        if sheet is None:
            raise ValueError(f"{shot['key']}: character {cid} needs an approved sheet")
        label = (bible["characters"].get(cid) or {}).get("label", cid)
        refs.append((sheet, f"the character sheet of {label} - PRIMARY IDENTITY REFERENCE: match 100% of this person's "
                            f"exact facial bone structure, eyes, brows, nose, jaw, age, hair, beard, headwear, costume "
                            f"cut and colors"))
    if characters:
        selected_anchors: list[tuple[Path, str]] = []
        for cid in characters:
            entry = (bible.get("characters") or {}).get(cid) or {}
            custom = bible_file(bible, bible_path, entry.get("style_anchor"))
            if custom and custom.is_file():
                anchor_p = custom
                anchor_note = "the approved Guofeng animation character style"
            elif is_female_character(cid, bible) and char_style_anchor_female and char_style_anchor_female.is_file():
                anchor_p = char_style_anchor_female
                anchor_note = "the approved female Guofeng animation character style"
            elif char_style_anchor:
                anchor_p = char_style_anchor
                anchor_note = "the approved Guofeng animation character style"
            else:
                continue
            if all(p.resolve() != anchor_p.resolve() for p, _ in refs) and all(
                p.resolve() != anchor_p.resolve() for p, _ in selected_anchors
            ):
                selected_anchors.append((anchor_p, anchor_note))
        for anchor_p, anchor_note in selected_anchors:
            refs.append((anchor_p, f"{anchor_note} (3D RENDERING SHADER & PROPORTION STYLE ONLY - UNRELATED PERSON, "
                                   "NEVER COPY THIS BENCHMARK'S FACE, JAW, EYES, BROWS, NOSE OR BEARD): match ONLY "
                                   "its simplified 3D planes, grouped hair sculpting and matte shading; preserve 100% "
                                   "of each cast member's distinct facial identity from their own character sheet"))
    if master_path is not None and not is_master and not derive:
        refs.append((master_path, "the approved master frame of this scene - keep the identical set geography, "
                                  "background landmarks, objects and lighting direction"))
    for sheet in item_sheets_for(shot, bible, bible_path):
        refs.append((sheet, "the object sheet - match the hull, structure, material, color and size of these "
                            "props and vehicles while depicting any described crew, operators, or passengers "
                            "visibly aboard"))
    for k in shot.get("ref_shots", []):
        refs.append((keyframes_dir / f"{k}.jpg", f"approved shot {k} of the same sequence - match its objects "
                                                  f"and set"))
    return refs


def roles_sentence(roles: list[str]) -> str:
    return "Reference images: " + "; ".join(f"image_{i} is {r}" for i, r in enumerate(roles, 1)) + "."


def compose_keyframe_prompt(shot: dict, bible: dict, roles: list[str]) -> str:
    body = shot.get("prompt")
    entry = state_description(shot, "entry_state")
    characters = shot_characters(shot, bible)
    if not body:
        prefix = CHAR_STYLE_PREFIX if characters else STYLE_PREFIX
        lead = ", ".join(x for x in (prefix, shot.get("framing", "").strip()) if x)
        # The broad action can include the ending. Prefer the authored opening pose.
        notes = shot.get("storyboard")
        first = notes.get("first") if characters and isinstance(notes, dict) else None
        if not entry and isinstance(first, str) and first.strip():
            entry = first.strip()
        body = lead if entry else f"{lead}, {shot['action'].strip()}"
    elif characters:
        body = animated_character_prompt(body)
    if entry:
        body = f"{body.rstrip('. ')}. At the opening instant, {entry}"
    cont_txt = continuity_clause(shot, bible)
    if needs_diegetic_ink_cue(f"{body} {cont_txt}") and DIEGETIC_PAPER_INK_CUE not in body:
        body = f"{body.rstrip('. ')}. {DIEGETIC_PAPER_INK_CUE}"
    return (f"{body.rstrip('. ')}. Continuity lock - {cont_txt}. "
            f"{roles_sentence(roles)} Full-bleed 16:9.")


def i2v_clause(shot: dict, bible: dict) -> str:
    """Appended to the positive LTX motion prompt so the clip keeps the locked objects stable."""
    entry = state_description(shot, "entry_state")
    exit_pose = state_description(shot, "exit_state")
    if entry or exit_pose:
        parts = [f"Retain the appearance of the setting, costumes and objects. {continuity_clause(shot, bible)}."]
        if entry:
            parts.append(f"At the start, {entry}.")
        if exit_pose:
            parts.append(f"By the end, {exit_pose}.")
        return " ".join(parts)
    return (f"Retain the appearance of the setting, lighting, costumes and objects while executing the described "
            f"physical action and framing progression - {continuity_clause(shot, bible)}.")


def i2v_clause_compact(shot: dict, bible: dict) -> str:
    """Compact low-dilution I2V anchor for character acting shots where keyframes already lock fine costume details."""
    sid = shot["scene"]
    sc = bible["scenes"][sid]
    env = scene_env(bible, sid, shot.get("scene_state"))
    anchors: list[str] = []
    light_bits = [env[f].strip() for f in ("light", "weather") if env.get(f, "").strip()]
    if light_bits:
        anchors.append(f"lighting ({', '.join(light_bits)})")
    else:
        anchors.append(f"setting ({sc.get('label') or sid})")
    cast_names = [
        str((bible.get("characters") or {}).get(cid, {}).get("label") or cid).strip()
        for cid in shot_characters(shot, bible)
    ]
    if cast_names:
        anchors.append(f"cast ({', '.join(cast_names)})")
    items = bible.get("items") or {}
    item_names = [
        str(items[iid].get("label") or iid).strip()
        for iid in effective_items(shot, bible)
        if iid in items
    ]
    if item_names:
        anchors.append(f"props ({', '.join(item_names)})")
    parts = [
        f"Preserve the exact face, costume, {', '.join(anchors)} from the input keyframes throughout the continuous motion."
    ]
    entry = state_description(shot, "entry_state")
    exit_pose = state_description(shot, "exit_state")
    if entry:
        parts.append(f"At the start, {entry}.")
    if exit_pose:
        parts.append(f"By the end, {exit_pose}.")
    return " ".join(parts)


def state_description(shot: dict, field: str) -> str:
    facts = shot.get(field, {})
    if not isinstance(facts, dict):
        return ""
    return ". ".join(v.strip().rstrip(".") for v in facts.values() if isinstance(v, str) and v.strip())


def action_state_issues(shots: list[dict]) -> list[list[str]]:
    """Check the given edit order. A scenic insert can leave an action unobserved until the return."""
    memory: dict[str, dict[str, tuple[str, str]]] = {}
    issues: list[list[str]] = [[] for _ in shots]
    for shot, row in zip(shots, issues):
        scene = shot.get("scene")
        if not scene or shot.get("continuity") is False:
            continue
        key = shot.get("key", "?")
        known = memory.setdefault(scene, {})
        resets = shot.get("reset_facts", [])
        if not isinstance(resets, list) or any(not isinstance(f, str) or not f.strip() for f in resets):
            row.append(f"{key}: reset_facts needs a list of fact keys")
        elif resets:
            if not isinstance(shot.get("continuity_break"), str) or not shot["continuity_break"].strip():
                row.append(f"{key}: reset_facts needs a continuity_break explaining the jump")
            else:
                for fact in resets:
                    known.pop(fact, None)
        for field in ("entry_state", "exit_state"):
            facts = shot.get(field, {})
            if not isinstance(facts, dict):
                row.append(f"{key}: {field} needs a JSON object mapping fact keys to visible phrases")
                continue
            for fact, value in facts.items():
                if not isinstance(fact, str) or not fact.strip() or not isinstance(value, str) or not value.strip():
                    row.append(f"{key}: {field} needs a nonempty fact key and a nonempty phrase for each fact")
                    continue
                phrase = " ".join(value.split()).rstrip(".").casefold()
                if field == "entry_state" and fact in known:
                    prev_key, prev_value = known[fact]
                    if phrase != " ".join(prev_value.split()).rstrip(".").casefold():
                        row.append(f"{key}: {fact} enters as '{value}', last seen in {prev_key} as '{prev_value}'")
                known[fact] = (key, value)
    return issues


# ---------------------------------------------------------------- lint

def _mentions(alias: str, text: str) -> bool:
    a = alias.lower().strip()
    if not a:
        return False
    if re.fullmatch(r"[a-z0-9 \-']+", a):
        return re.search(rf"(?<![a-z]){re.escape(a)}(?:e?s)?(?![a-z])", text) is not None
    return a in text


def _lock_problems(where: str, lock: str) -> list[str]:
    out = (
        footwear_issues(where, lock)
        + character_style_issues(where, lock)
        + eerie_imagery_issues(where, lock)
        + eye_style_issues(where, lock)
        + blank_paper_issues(where, lock)
    )
    low = lock.lower()
    for w in I2V_BANNED_WORDS:
        if re.search(rf"(?<![a-z]){w}(?![a-z])", low):
            out.append(f"{where}: lock contains I2V-banned word '{w}' (bleeds into LTX prompts)")
    if NEGATION_RE.search(lock):
        out.append(f"{where}: lock contains a negated noun ('no/without ...'); describe only what IS there")
    return out


def lint(
    spec: dict,
    bible: dict | None,
    *,
    bible_path: Path | None = None,
    spec_path: Path | None = None,
    check_files: bool = False,
) -> dict:
    issues: list[str] = []
    warnings: list[str] = []
    if bible is None:
        return {"status": "failed", "issues": ["keyframe spec has no continuity_bible (props, vehicles, costumes "
                                                 "and sets would be free-drawn per shot and drift at every cut)"],
                "warnings": [], "scenes": {}, "items": {}}
    scenes = bible.get("scenes") or {}
    items = bible.get("items") or {}
    chars = bible.get("characters") or {}
    if not scenes:
        issues.append("bible defines no scenes")

    default_wardrobes: dict[str, list[str]] = {}
    face_locks: dict[str, list[str]] = {}
    returning_cast = {cid: ch for cid, ch in chars.items() if ch.get("identity_reference") is not None}
    if returning_cast:
        shared = str(Path(__file__).resolve().parents[2] / "shared" / "scripts")
        if shared not in sys.path:
            sys.path.insert(0, shared)
        from character_reference import read_identity_reference
        from episode_standards import hash_file

        base = spec_path.parent if spec_path else (bible_path.parent if bible_path else Path("."))
        rejected = resolve_path(base, spec.get("char_style_reject_board"))
        reject_hash = hash_file(rejected) if check_files and rejected and rejected.is_file() else None
        for cid, ch in returning_cast.items():
            try:
                read_identity_reference(cid, ch, bible_path, check_files=check_files, reject_board_hash=reject_hash)
            except (ValueError, OSError) as exc:
                issues.append(str(exc))
    for cid, ch in chars.items():
        face_lock = ch.get("lock", "").strip()
        if len(face_lock) < MIN_LOCK_CHARS:
            issues.append(f"character {cid}: lock missing/too vague (age, face, hair/beard, headwear, robe cut, "
                          f"colors, material, belt, shoes)")
        else:
            if not FACIAL_GEOMETRY_RE.search(face_lock):
                warnings.append(
                    f"character {cid}: lock lacks concrete facial bone-structure geometry (face/jaw shape, brows, "
                    "eyes, nose, cheekbones, or beard/clean-shaven); vague locks cause the generator to clone "
                    "char_style_anchor's face (see continuity-bible.md#distinct-facial-identity-and-cast-diversity-anti-clone)"
                )
            if not ch.get("identical_twin"):
                norm_lock = " ".join(face_lock.split()).casefold()
                face_locks.setdefault(norm_lock, []).append(cid)
        issues += _lock_problems(f"character {cid}", face_lock)
        states = ch.get("states") or {}
        default_outfit = _state_def(states, "default")["text"].strip()
        if not default_outfit:
            warnings.append(
                f"character {cid}: states.default is empty; declare dynasty- and role-accurate garment cut, "
                "textiles, hairstyle/headwear and ornaments so generation does not default to generic peasant attire"
            )
        elif not ch.get("shared_uniform"):
            norm_outfit = " ".join(default_outfit.split()).casefold()
            default_wardrobes.setdefault(norm_outfit, []).append(cid)
        role_context = " ".join(
            str(ch.get(k) or "") for k in ("role", "label")
        )
        wardrobe_blob = " ".join([
            str(ch.get("lock") or ""),
            *(_state_def(states, sid)["text"] for sid in states),
        ])
        peasant_hit = PEASANT_ATTIRE_RE.search(wardrobe_blob)
        if peasant_hit and not RURAL_ROLE_RE.search(role_context):
            warnings.append(
                f"character {cid}: wardrobe mentions rustic/peasant attire ('{peasant_hit.group()}') without a "
                "declared rural/labor role; verify whether the poem/commentary depicts rural labor rather than "
                "a scholar, official, noblewoman, musician, traveler or warrior (see continuity-bible.md#dress-for-the-passage)"
            )
        female = is_female_character(cid, bible)
        unadorned_ok = bool(UNADORNED_FEMALE_OK_RE.search(role_context))
        for sid in states:
            st = _state_def(states, sid)
            st_text = st["text"].strip()
            issues += _lock_problems(f"character {cid} state {sid}", st_text)
            worn = effective_items({"use_char": True, "characters": [cid], "char_state": sid}, bible)
            active_owned = " ".join(items[i].get("lock", "") for i in worn if i in items
                                    and items[i].get("owner", cid) == cid)
            outfit_combined = f"{st_text} {active_owned}".strip()
            if st_text and not allows_plain_attire(ch, sid, bible, cid=cid):
                plain_hit = PLAIN_ATTIRE_RE.search(st_text)
                if plain_hit:
                    warnings.append(
                        f"character {cid} state {sid}: attire reads overly plain/austere ('{plain_hit.group()}'); "
                        "upgrade non-labor roles to Light Chaser theatrical richness with contrasting layered collars, "
                        "luminous silk/damask weave, embroidered or brocade borders, waist belt/pendant and coordinated "
                        "headwear/ornaments (see continuity-bible.md#dress-for-the-passage)"
                    )
                if not (COSTUME_TEXTILE_CRAFT_RE.search(outfit_combined) and COSTUME_ORNAMENT_DETAIL_RE.search(outfit_combined)):
                    warnings.append(
                        f"character {cid} state {sid}: outfit lacks theatrical textile/trim or accessory richness "
                        "(reads too plain); specify layered silk/damask/gauze tailoring with woven or embroidered "
                        "borders AND refined waist/head accessories (e.g. gilt/jade belt clasp, pendant, sash tassel, "
                        "or coordinated headwear/ornaments) (see continuity-bible.md#dress-for-the-passage)"
                    )
            if female and st_text and not unadorned_ok and not UNADORNED_STATE_RE.search(sid):
                mens_shoe_hit = PLAIN_MENS_FOOTWEAR_RE.search(st_text)
                if mens_shoe_hit:
                    warnings.append(
                        f"character {cid} state {sid}: female role uses generic/men's footwear ('{mens_shoe_hit.group()}'); "
                        "differentiate women's footwear (e.g. slender embroidered silk slippers, upturned cloud-toe shoes, "
                        "or piped dyed-silk flat shoes with continuous soles) from men's footwear"
                    )
                removed_ornament = any(FEMALE_HAIR_ORNAMENT_RE.search(items[i].get("lock", ""))
                                       for i in st["removes"] if i in items and items[i].get("owner") == cid)
                if not FEMALE_HAIR_ORNAMENT_RE.search(outfit_combined) and not removed_ornament:
                    warnings.append(
                        f"character {cid} state {sid}: female state names no hair ornaments/headpieces; "
                        "describe the chosen coiffure and its visible ornaments for this occasion "
                        "(see continuity-bible.md#scene-rich-womens-coiffure-and-head-ornaments)"
                    )
            for iid in st["removes"] + st["adds"]:
                if iid not in items:
                    issues.append(f"character {cid} state {sid}: unknown item '{iid}'")
    for cids in face_locks.values():
        if len(cids) > 1:
            warnings.append(
                f"characters {cids}: share identical facial lock text; differentiate skull/jaw shape, age, brows, "
                "eyes, nose and facial hair so cast members do not clone faces (set identical_twin=true only for actual twins)"
            )
    for cids in default_wardrobes.values():
        if len(cids) > 1:
            warnings.append(
                f"characters {cids}: share identical states.default wardrobe text; differentiate silhouette, "
                "garment cut, textiles, headwear and ornaments across distinct roles (set shared_uniform=true if intentional)"
            )
    for iid, it in items.items():
        if it.get("kind") not in ITEM_KINDS:
            issues.append(f"item {iid}: kind must be one of {sorted(ITEM_KINDS)}")
        lock = it.get("lock", "")
        if len(lock.strip()) < MIN_LOCK_CHARS:
            issues.append(f"item {iid}: lock missing/too vague (name shape, material, color, size, distinctive mark, "
                          f"and which hand/side it is on)")
        issues += _lock_problems(f"item {iid}", lock)
        if not it.get("sealed_closed") and needs_diegetic_ink_cue(lock) and not WRITTEN_INK_RE.search(lock):
            warnings.append(
                f"item {iid}: paper/letter/scroll lock mentions no visible brush-ink writing or ruled column borders "
                "(risks rendering as blank white paper); describe warm handmade Xuan paper with vertical columns of "
                "refined dark-ink Chinese brush handwriting (see art-bible.md#diegetic-paper-letters-and-ink-writing)"
            )
        occ = str(it.get("occupants") or "").strip()
        if occ:
            issues += _lock_problems(f"item {iid}.occupants", occ)
        if it.get("persistent") and it.get("owner") not in chars:
            issues.append(f"item {iid}: persistent items need an owner that is a bible character")
    for sid, sc in scenes.items():
        if len(sc.get("lock", "").strip()) < MIN_LOCK_CHARS:
            issues.append(f"scene {sid}: set lock missing/too vague (geography, landmarks, ground, background "
                          f"silhouettes, architecture)")
        issues += _lock_problems(f"scene {sid}", sc.get("lock", ""))
        for f in SCENE_ENV_FIELDS:
            if not str(sc.get(f, "")).strip():
                issues.append(f"scene {sid}: missing {f}")
            issues += _lock_problems(f"scene {sid}.{f}", str(sc.get(f, "")))
        if sc.get("palette"):
            issues += _lock_problems(f"scene {sid}.palette", str(sc.get("palette", "")))
        smap_txt = spatial_map_text(sc)
        if smap_txt:
            issues += _lock_problems(f"scene {sid}.spatial_map", smap_txt)
        if WATERWAY_RE.search(sc.get("lock", "")):
            flow_ctx = " ".join([str(sc.get("screen_direction") or ""), smap_txt])
            if not WATERWAY_FLOW_RE.search(flow_ctx):
                warnings.append(
                    f"scene {sid}: set lock includes a waterway without a continuous entry-to-exit flow path in "
                    "screen_direction or spatial_map; declare where water enters, how it passes beneath any "
                    "bridge/landmark, and where it exits off-frame so streams never dead-end under trees or vanish mid-field"
                )
        for st_id, st in (sc.get("states") or {}).items():
            for f, v in st.items():
                issues += _lock_problems(f"scene {sid} state {st_id}.{f}", str(v))

    all_keys = [s.get("key") for s in spec.get("shots", [])]
    for k, n in Counter(all_keys).items():
        if n > 1:
            issues.append(f"duplicate shot key {k}")
    shot_by_key = {s.get("key"): s for s in spec.get("shots", [])}
    issues.extend(problem for row in action_state_issues(spec.get("shots", [])) for problem in row)

    per_scene: dict[str, list[str]] = {}
    item_usage: Counter = Counter()
    prev_scene_state: dict[str, str] = {}
    prev_char_state: dict[str, str] = {}
    for s in spec.get("shots", []):
        k = s.get("key", "?")
        for field in ("prompt", "action", "framing"):
            val = str(s.get(field) or "")
            issues += footwear_issues(f"{k}.{field}", val)
            issues += character_style_issues(f"{k}.{field}", val)
            issues += eerie_imagery_issues(f"{k}.{field}", val)
            issues += eye_style_issues(f"{k}.{field}", val)
            issues += blank_paper_issues(f"{k}.{field}", val)
        sb = s.get("storyboard")
        if isinstance(sb, dict):
            # Screen visual descriptions only; text_cue quotes the original poem verbatim.
            for field in ("framing", "first", "action", "last", "visual_evidence", "opening_hook"):
                val = str(sb.get(field) or "")
                issues += footwear_issues(f"{k}.storyboard.{field}", val)
                issues += character_style_issues(f"{k}.storyboard.{field}", val)
                issues += eerie_imagery_issues(f"{k}.storyboard.{field}", val)
                issues += eye_style_issues(f"{k}.storyboard.{field}", val)
                issues += blank_paper_issues(f"{k}.storyboard.{field}", val)
        if not uses_continuity(s, bible):
            continue
        if not s.get("action") and not s.get("prompt"):
            issues.append(f"{k}: needs action (preferred) or prompt")
        sid = s.get("scene")
        if not sid:
            issues.append(f"{k}: missing scene (every continuity shot belongs to exactly one bible scene; set "
                          f"\"continuity\": false only for sheets/bootstraps)")
            continue
        if sid not in scenes:
            issues.append(f"{k}: unknown scene '{sid}'")
            continue
        per_scene.setdefault(sid, []).append(k)
        brk = s.get("continuity_break")
        sst = s.get("scene_state", "default")
        if sst != "default" and sst not in (scenes[sid].get("states") or {}):
            issues.append(f"{k}: unknown scene_state '{sst}' for {sid}")
        if sid in prev_scene_state and prev_scene_state[sid] != sst and not brk:
            issues.append(f"{k}: scene {sid} changes state {prev_scene_state[sid]} -> {sst} without "
                          f"continuity_break (time/weather/light would jump at the cut)")
        prev_scene_state[sid] = sst
        on_screen = shot_characters(s, bible)
        if s.get("use_char") and not on_screen:
            issues.append(f"{k}: use_char=true needs a character in the bible")
        for cid in on_screen:
            if cid not in chars:
                issues.append(f"{k}: unknown character '{cid}'")
                continue
            cst = char_state_id(s, cid)
            if not (spec.get("char_sheet") or character_sheet_for(cid, bible, bible_path, None, cst)):
                issues.append(f"{k}: no approved character sheet specified for {cid}")
            if cst != "default" and cst not in (chars[cid].get("states") or {}):
                issues.append(f"{k}: unknown char_state '{cst}' for {cid}")
            if cid in prev_char_state and prev_char_state[cid] != cst and not brk:
                issues.append(f"{k}: {cid} costume state {prev_char_state[cid]} -> {cst} without continuity_break")
            prev_char_state[cid] = cst
        allowed = scenes[sid].get("allowed_items")
        for iid in s.get("items", []):
            if iid not in items:
                issues.append(f"{k}: unknown item '{iid}'")
            elif allowed is not None and iid not in allowed:
                issues.append(f"{k}: item '{iid}' is not in allowed_items of scene {sid}")
        eff = effective_items(s, bible)
        for iid in eff:
            if iid in items:
                item_usage[iid] += 1
        shot_text = [str(s.get(f, "")) for f in ("prompt", "action", "framing")]
        for field in ("entry_state", "exit_state"):
            description = state_description(s, field)
            issues += _lock_problems(f"{k}.{field}", description)
            shot_text.append(description)
        text = " ".join(shot_text).lower()
        sb_blob = " ".join(str(sb.get(f) or "") for f in ("framing", "first", "action", "last", "visual_evidence")) if isinstance(sb, dict) else ""
        item_blob = " ".join(str((items.get(iid) or {}).get("lock") or "") for iid in eff)
        paper_blob = " ".join([*shot_text, sb_blob, item_blob])
        if not s.get("sealed_paper_ok") and needs_diegetic_ink_cue(paper_blob) and not WRITTEN_INK_RE.search(paper_blob):
            warnings.append(
                f"{k}: shot depicts physical paper/letter/scroll without describing visible brush-ink writing "
                "(risks rendering as blank white paper); describe warm handmade Xuan paper with vertical columns of "
                "refined dark-ink Chinese brushwork (see art-bible.md#diegetic-paper-letters-and-ink-writing)"
            )
        for iid, it in items.items():
            for bad in it.get("forbid", []):
                if _mentions(bad, text):
                    issues.append(f"{k}: '{bad}' is a forbidden variant of item {iid}")
            if iid not in eff:
                for al in it.get("aliases", []):
                    if _mentions(al, text):
                        issues.append(f"{k}: text mentions '{al}' but item {iid} is not in this shot's items "
                                      f"(undeclared objects are free-drawn and drift)")
                        break
        spec_neg = str(s.get("negative_prompt", spec.get("negative_prompt", "")) or "")
        for iid in eff:
            it = items.get(iid) or {}
            if it.get("kind") != "vehicle":
                continue
            unmanned_justified = (
                bool(it.get("unmanned_allowed"))
                or bool(s.get("unmanned_ok"))
                or s.get("vehicle_state") == "moored_empty"
                or s.get("vehicle_scale") == "pinpoint"
            )
            if unmanned_justified:
                continue
            has_occ = bool(str(it.get("occupants") or "").strip()) or bool(
                VEHICLE_OCCUPANT_RE.search(f"{it.get('lock', '')} {text}")
            )
            if not has_occ:
                issues.append(
                    f"{k}: vehicle '{iid}' has no visible operator or passenger (ghost-vehicle risk); "
                    f"add 'occupants' to '{iid}' in continuity_bible.json (e.g. boatman/driver + passenger), "
                    f"describe who is aboard in action/prompt, or set 'vehicle_state': 'moored_empty' / "
                    f"'vehicle_scale': 'pinpoint' / 'unmanned_ok': true only if the poem intentionally shows "
                    f"an empty craft"
                )
            elif MULTI_PERSON_NEG_RE.search(spec_neg):
                warnings.append(
                    f"{k}: populated vehicle '{iid}' shares a negative_prompt that suppresses multiple people "
                    f"('{MULTI_PERSON_NEG_RE.search(spec_neg).group()}'); override negative_prompt or remove "
                    f"multi-person suppression so crew/passengers are not erased"
                )
        for rk in s.get("ref_shots", []):
            base_rk = str(rk).split("/", 1)[0]
            if base_rk not in shot_by_key:
                issues.append(f"{k}: ref_shots '{rk}' is not a shot key")
            elif not s.get("use_char") and shot_by_key[base_rk].get("use_char"):
                warnings.append(f"{k}: scenic shot references occupied view {rk}; check for a stray figure")
        if s.get("derive") and not scenes[sid].get("master"):
            issues.append(f"{k}: derive=true needs a master for scene {sid}")

    for sid, ks in per_scene.items():
        m = scenes[sid].get("master")
        if len(ks) >= 2 and not m:
            issues.append(f"scene {sid} has {len(ks)} shots but no master (approve one wide establishing frame "
                          f"first and reference it from the rest)")
        if m and m not in ks:
            issues.append(f"scene {sid}: master '{m}' is not one of its shots {ks}")
        if shot_by_key.get(m, {}).get("use_char") and any(not shot_by_key.get(k, {}).get("use_char") for k in ks):
            warnings.append(f"scene {sid}: scenic coverage references a master with a character. Consider an "
                            "approved empty wide of this set as master to keep landscape inserts unoccupied.")
        active_shots = [
            k for k in ks
            if not shot_by_key.get(k, {}).get("reference_only")
            and not shot_by_key.get(k, {}).get("background_plates")
        ]
        if len(active_shots) >= 5 and not spatial_map_text(scenes[sid]):
            warnings.append(
                f"scene {sid}: {len(active_shots)} active shots share this set without a spatial_map; "
                "add spatial_map (exact fixed landmark counts, left/center/right and near/far placement, "
                "and continuous waterway/road entry-to-exit path) so coverage angles stay topologically locked"
            )
        if len(active_shots) >= 8:
            warnings.append(
                f"scene {sid}: {len(active_shots)} active shots depend on a single scene master; split distinct "
                "physical zones (e.g. bridge/village fork vs open road vs mountain pass, or eye-level vs high aerial "
                "vista) into separate scenes with linked master_image files so distant angles never hallucinate "
                "displaced landmarks, changed house counts, or severed waterways"
            )
    for sid in scenes:
        if sid not in per_scene:
            warnings.append(f"scene {sid} is defined but unused")

    multi = sorted(i for i, c in item_usage.items() if c >= 2 and items[i].get("kind") in SHEET_KINDS)
    if multi and not bible.get("item_sheet") and not all(items[i].get("sheet") for i in multi):
        issues.append(f"items {multi} recur across shots but bible has no item_sheet (generate one object "
                      f"turnaround sheet from the style anchor and approve it)")
    for iid in items:
        if iid not in item_usage:
            warnings.append(f"item {iid} is defined but never in frame")

    files: dict[str, bool] = {}
    if check_files:
        if bible.get("item_sheet"):
            files["item_sheet"] = bool(bible_file(bible, bible_path, bible["item_sheet"]).is_file())
        for cid, ch in chars.items():
            if ch.get("sheet"):
                files[f"char_sheet:{cid}"] = bool(bible_file(bible, bible_path, ch["sheet"]).is_file())
            for sid, state in (ch.get("states") or {}).items():
                if isinstance(state, dict) and state.get("sheet"):
                    files[f"char_sheet:{cid}:{sid}"] = bible_file(bible, bible_path, state["sheet"]).is_file()
        for iid, it in items.items():
            if it.get("sheet"):
                files[f"item_sheet:{iid}"] = bool(bible_file(bible, bible_path, it["sheet"]).is_file())
        base_dir = spec_path.parent if spec_path else (bible_path.parent if bible_path else Path("."))
        for name in ("style_anchor", "char_style_anchor", "char_style_anchor_female", "char_sheet"):
            if spec.get(name):
                resolved = resolve_path(base_dir, str(spec[name]))
                files[name] = bool(resolved and resolved.is_file())
        for name, ok in files.items():
            if not ok:
                issues.append(f"missing reference file: {name}")

    return {
        "status": "passed" if not issues else "failed",
        "issues": issues,
        "warnings": warnings,
        "scenes": {sid: {"shots": ks, "master": scenes[sid].get("master")} for sid, ks in per_scene.items()},
        "items": dict(item_usage),
        "files": files,
    }
