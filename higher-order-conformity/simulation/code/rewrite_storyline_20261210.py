"""Apply the approved model-first storyline to the frozen, verified source.

No observations, numerical estimates, equations, or simulation rules are changed.
The source-to-source map makes reordering and authorized cross-reference changes
auditable independently of paragraph positions.
"""
from pathlib import Path
import copy, json, re, shutil
from docx import Document
from store import ROOT

FOLDER=ROOT/'storyline_revision_20261210'
BASE=FOLDER/'baseline'
SRC=ROOT/'manuscript/source'
TITLE='流行意见何时成为群体智慧？\n异步高阶从众模型及其群体效应'
ENGLISH='When Does Popularity Become Collective Wisdom?\nAn Asynchronous Higher-Order Conformity Model and Its Collective Effects'

def renumber(t):
    t=re.sub(r'图\s*([56])(?=[a-f\s，。、；）]|$)',lambda m:'图 '+{'5':'6','6':'5'}[m.group(1)],t)
    return re.sub(r'表\s*([1-4])(?=[\s，。、；）]|$)',lambda m:'表 '+str(int(m.group(1))+1),t)

def main():
    old=json.loads((BASE/'sections.json').read_text())
    blocks=copy.deepcopy(old)
    for b in blocks:
        for field in ['text','caption']:
            if field in b:b[field]=renumber(b[field])
    edits={
      0:'2　异步高阶共同参照从众模型',
      1:'本文提出异步高阶共同参照从众模型，将从众写为一次局部事件中的集体更新机制。普通边和三人面确定参与者，独立泊松时钟触发事件；候选意见在日常观察中的密集程度与当场获得的相似意见支持共同决定参照概率。每场只抽取一次共同参照，参与者随后基于同一会前状态联合修订。图 1 展示成对事件、关闭同场支持的高阶事件，以及具有同场支持的完整高阶事件。',
      18:'同场支持刻画一个判断在当次互动中得到的响应。本文采用三角核 Kₕ(z)＝max(0,1−|z|/h)：意见越接近，支持越强；距离达到 h 后支持归零。支持来自当前事件的其他成员，日常密集度则来自候选者的固定观察名单。对参与集 G 中的候选者 r，定义得分及共同参照概率',
      21:'社会影响理论强调多源支持的增强作用（Latané，1981），概率选择采用正权重指数归一化形式（Luce，1959）。本文把同场支持写入候选得分，使其随事件成员及会前意见变化。γ≥0 控制支持强度。随后只抽取一次共同参照 R，在场成员共同读取会前状态并修订：',
      24:'2.4　事件条件化参照与联合跳跃',
      27:'第三位成员更接近 j 时，其支持可以抵消乃至逆转 j 的日常密集度劣势。因此，即使 i、j 的意见和各自观察名单保持相同，改变共同在场者仍会改变两人的相对入选机会。M2−M0 将这一事件条件化选择的群体贡献分离出来，图 S1b 给出数值核验。',
      30:'在本文的独立成对共同参照规则下，每场至多一人的意见改变，瞬时交叉跳跃量为零；面事件则让多个成员同时向同一个随机参照移动。式（8）刻画这一联合更新结构。第三位成员位于另两人的同侧之外或两者之间时，交叉项分别可为正或负。M0 引入共享参照的联合跳跃，M2 进一步改变这次跳跃的参照分布。',
      40:'在场意见完全相同时，均值位移为零；簇数减少后保留的簇内差异仍允许位移累积。模型由此产生两类群体结果：参照选择改变不同意见簇的持续过程，也改变意见对群体均值的贡献。两类结果分别以分歧持续和定向位移测量。',
      85:'4　异步高阶从众的群体效应',
      86:'4.1　同场支持延长双峰分歧持续',
      92:'4.2　流行意见获得定向集体影响',
      99:'4.4　被放大意见的准确性决定智慧收益与代价',
      100:'高阶从众对群体智慧的作用由固定真值的信息结构实验检验。知情者围绕真实答案判断，偏差者围绕共同偏差中心判断；改变知情者比例及共同偏差，可以检验同一更新机制何时汇聚准确信息、何时放大误差（图 6）。Mean 保持初始均值，作为统一准确性基线。',
      105:'4.3　紧密偏差少数获得超额影响',
      114:'4.5　真实人类判断支持密集参照的行为基础',
      119:'留出模型对群体误差变化的预测呈现相同的准确性差异：密集参照的收益主要集中在 A₀＞0 的轮次，A₀＜0 的收益区间包含零（图 S12）。人类实验支持密集参照的行为基础，并将起始准确性排布与后续移动方向、收益幅度联系起来；配对仿真则进一步识别同场支持对这些结果的增量。',
      120:'4.6　机制方向在参数、规模与拓扑扩展中保持',
      125:'本文提出的异步高阶从众模型，把同场支持引入连续意见的概率参照，并用共享参照组织参与者的联合修订。候选者的日常密集度给出观察背景，当场成员的相似意见改变其入选机会；成对与高阶事件由独立泊松时钟触发，在统一参与预算下形成连续时间过程。参照胜算揭示成员组合怎样改变选择，交叉跳跃量刻画共享参照带来的联合更新，均值与风险生成元描述相应的群体变化。复合传染强调多源强化（Centola 和 Macy，2007；Centola，2010），本文的新机制进一步明确了同场支持如何作用于连续判断的共同参照。',
      126:'模型揭示了同一机制在不同群体尺度上的表现。单场联合修订收缩意见差，同场支持却可以延长双峰分歧持续；群体均值同时可能朝流行意见移动。逐节点暴露匹配区分联合修订与同场支持，MATCH-A/B 在固定普通边和成对共现次数后识别成员组合的作用。与高阶有界信任中的互动资格、多数规则中的状态竞争相对应（Hickok 等，2022；Schawe 和 Hernández，2022；Noonan 和 Lambiotte，2021），概率共同参照使连续意见的选择和联合修订都成为可分析的事件机制。',
      127:'影响分配和群体智慧的结果显示，意见紧密度可以使人数优势难以转化为准确性优势。紧密的偏差少数获得高于其参与份额的参照机会，并在终点判断中保留超额权重；分散的知情多数因而仍可能承担更高误差。参照来源与路径权重提供了直接证据。固定真值实验中的智慧收益和代价，则取决于被放大意见的准确性：支持集中于准确信号时帮助纠偏，集中于共同偏差时扩大误差。社会信息响应的异质性（Moussaïd 等，2013；Madirolas 和 de Polavieja，2015；Jayles 等，2017）及党派网络中的估计改善（Becker 等，2019），也表明评价社会影响需要结合被传播的判断。',
      128:'分歧持续与集体偏移刻画影响分配的不同侧面。时序分解显示，检出簇数减少后位移仍会累积；风险分解进一步说明，纠偏漂移和随机跳跃共同决定准确性收益。对有客观答案的集体研判，这意味着讨论组织的评价需要同时记录意见如何集中、哪些判断获得影响，以及最终估计是否更准确。人数和规模只有通过具体信息环境才能形成聚合优势，这与群体决策中的信息条件相衔接（Kao 和 Couzin，2014）。',
      129:'两类真实数据分别连接了模型的结构基础和行为基础。高中与医院的同时接触三元组提供实测高阶事件机会，同一动力学在这些固定拓扑上复现支持增量。人类判断记录保留实际可见对象，群体留出预测显示密集参照优于普通平均及两类距离加权，与中位数的预测表现接近。结构检验和行为检验共同支持本文机制的现实相关性，并为进一步记录逐场互动与参照来源提供了可检验设计。',
      130:'后续研究可沿三个方向推进：将共同参照扩展到四人及以上事件，观察支持如何随事件规模累积；在记录成员、时点及真值的行为实验中估计同场支持；在相同参与预算下比较同步与异步时间组织。当前数值边界定位智慧收益与代价的有限时间分界，严格临界行为可结合极限分析与有限规模诊断继续研究。规范改变实验的临界少数针对集体约定转换定义（Centola 等，2018），为区分不同类型的群体边界提供了参照。非指数等待时间则可结合非马尔可夫事件算法研究（Masuda 和 Rocha，2018）。',
      132:'本文提出异步高阶共同参照从众模型，将日常流行性、同场支持和联合修订连接为统一的事件过程。该模型揭示了高阶从众的多种群体效应：同场支持延长双峰分歧持续，流行意见获得定向集体影响，紧密偏差少数能够使分散知情多数受损。固定真值实验进一步表明，群体智慧的收益与代价取决于被放大意见的准确性。解析结果、多拓扑配对仿真及真实判断检验，为这一新机制及其群体后果提供了相互补充的证据。',
    }
    edits.update({
      4:'设 V＝{1,…,N} 为成员集合，E 为普通边集，F 为三人面集。每个面的三条边界边均属于 E，故 (V,E,F) 构成单纯复形的二维骨架。普通边承载成对事件，面承载共同发生的三人事件；闭合三角形只有被纳入 F 后才产生高阶事件。成员 i 的连续意见记为 xᵢ(t)∈[0,1]。这种表示区分了多节点连接形式与共同发生的动力学作用（Benson 等，2016；Battiston 等，2021）。',
      7:'较低的近邻离散度表示候选意见在日常观察范围内更密集，本文据此定义局部“流行性”。它可以来自更多人的相近判断，也可以来自较少但更加集中的判断。观察名单为空时令 dᵣ＝0。经典频率从众强调对常见变体的偏好（Boyd 和 Richerson，1985；Henrich 和 Boyd，1998；Efferson 等，2008），这里通过意见距离将流行性扩展到连续判断。群体方向分析以初始全局主峰 c₀ 表示流行意见的位置。观察名单 Sᵣ 提供候选者的日常信息，事件名单 G 确定本场参与者。',
      9:'每条边 e 和每个面 f 分别设置速率为 λ₁、λ₂ 的独立泊松时钟。接触时点与拓扑分别表示，与时序网络的建模思路一致（Holme 和 Saramäki，2012）；指数等待时间及事件叠加采用连续时间随机模拟的标准构造（Gillespie，1977）。令 η∈[0,1] 为高阶事件贡献的预期参与人次占比。E、F 均非空时，取',
      23:'非参与者保持原值；参照者向自身修订，故本场意见不变。在场任意两人的意见差缩为会前的 1−μ 倍，全体意见始终位于初始凸包内。凸组合修订与加权意见更新及部分妥协规则相衔接（Friedkin 和 Johnsen，1990；Deffuant 等，2000；Castellano 等，2009）。β 调节日常局部从众，γ 调节同场支持，h 给出支持半径；μ 决定修订幅度，同时影响漂移速度和随机跳跃。局部收缩与全体方差的关系见补充材料 A.2。',
      70:'效应量均先在各网络内平均 20 个配对任务，再以独立网络为整块进行 4,000 次 bootstrap，计算百分位 95% 区间（Efron，1979）。曲线和相图采用逐点、逐条件区间。相对效应分别取 ΔL/L(M0)、定向位移/初始主峰—均值差及 ΔMSE/MSE₀，以总体均值之比计算，并在重采样中共同重估分子、分母。固定接触拓扑按 240 个配对任务重采样；公开实验在条件内按真实群体分块，群体与轮次交叉重采样采用行列分别重采样的构造（Owen，2007）。',
    })
    for i,t in edits.items():blocks[i]['text']=t
    blocks[2]['caption']='图 1　从成对修订到事件条件化共同参照。a，成对事件按日常局部密集度选择参照。b，M0 使三人共享一次参照抽样，并基于同一会前状态联合修订。c，M2 在相同成员与会前状态下加入同场支持，改变候选入选概率及修订方向。顶部表示边、面事件由独立泊松时钟依次触发。节点下方为状态值 x，柱形为选择概率 p，金色环为抽取的共同参照。示例取 β＝5、h＝0.10、μ＝0.25，局部离散度为 (0.02,0.08,0.10)，共用随机数 u＝0.40；状态与概率由式（4）—（6）计算。'
    # Reorder mechanisms -> drift -> compact minority -> accuracy boundary.
    order=list(range(99))+[105,106,107,109,110,111,99,100,101,102,103,104,108,112,113]+list(range(114,len(blocks)))
    assert sorted(order)==list(range(len(blocks)))
    result=[];mapping=[]
    comparison=dict(kind='table',caption='表 1　与相关模型的机制联系及本文新增对象。比较围绕参照形成、更新单元及可识别结果展开；同一类别包含不同具体实现。',
      headers=['相关模型','参照或作用规则','本文承接与扩展'],widths=[.25,.35,.40],rows=[
       ['加权平均与部分妥协（DeGroot，1974；Deffuant 等，2000）','按给定权重聚合或成对修订，刻画意见趋同和分化。','保留凸组合修订；由事件条件化的概率参照决定修订方向。'],
       ['连续意见从众（Heinrich Mora 等，2025；Denton 等，2026）','依据意见空间中的局部密集程度选择或赋权，联系流行性、偏移及准确性。','将日常密集度与当场支持分开，使同一候选的选择机会随同场成员改变。'],
       ['高阶非线性共识（Neuhäuser 等，2020，2021）','以群体为作用单元，研究非线性高阶作用及均值变化。','显式抽取共同参照，刻画共享随机跳跃，并在参与暴露匹配下分解联合修订与支持。'],
       ['本文：异步高阶共同参照','边、面独立泊松触发；事件条件化选择；同一会前状态下联合修订。','将参照机会、终点影响权重及真值风险相连，识别局部收缩伴随分歧延长及紧密偏差少数的超额影响。']])
    for i in order:
        mapping.append(dict(old_index=i,new_index=len(result),kind=blocks[i]['kind']))
        result.append(blocks[i])
        if i==23:result.append(comparison)
    for b in result:
        if b.get('name')=='Fig6_density_majority':b['name']='Fig5_density_majority'
        elif b.get('name')=='Fig5_wisdom_alignment':b['name']='Fig6_wisdom_alignment'
    for a,b in [('Fig6_density_majority','Fig5_density_majority'),('Fig5_wisdom_alignment','Fig6_wisdom_alignment')]:
        for suffix in ['pdf','png']:
            src=ROOT/'figures'/f'{a}.{suffix}'
            if src.exists():shutil.copyfile(src,ROOT/'figures'/f'{b}.{suffix}')
            elif suffix=='pdf':assert (ROOT/'figures'/f'{b}.{suffix}').exists()
        old_meta=ROOT/'figures'/f'{a}.json'
        if not old_meta.exists():old_meta=BASE/f'{a}.json'
        meta=json.loads(old_meta.read_text());meta['name']=b
        (ROOT/'figures'/f'{b}.json').write_text(json.dumps(meta,ensure_ascii=False,indent=2)+'\n')
    (SRC/'sections.json').write_text(json.dumps(result,ensure_ascii=False,indent=2)+'\n')
    si=json.loads((BASE/'si_sections.json').read_text())
    for b in si:
        for field in ['text','caption']:
            if field in b:b[field]=renumber(b[field])
    (SRC/'si_sections.json').write_text(json.dumps(si,ensure_ascii=False,indent=2)+'\n')
    front=Document(BASE/'frontmatter.docx')
    newfront={0:TITLE,1:ENGLISH,
      3:'多人交流中的从众既取决于周围流行什么，也取决于一个判断在当场得到怎样的支持。如何把这种集体响应写入连续意见的更新机制，是理解高阶互动中群体判断的关键。',
      4:'本文提出异步高阶共同参照从众模型：成对与三元事件由独立泊松时钟触发，候选意见的日常局部密集度与同场支持共同决定参照概率，参与者随后基于同一会前状态向所抽取的共同参照修订。',
      5:'在统一预期参与预算下，解析与多拓扑配对仿真揭示了这一机制的多种群体效应：同场支持延长双峰分歧持续，局部流行意见产生定向集体偏移，紧密的偏差少数获得超额影响并使分散的知情多数受损。',
      6:'固定真值实验显示，高阶从众既能汇聚准确信息，也能放大共同偏差，其群体智慧收益取决于被放大意见的准确性。暴露匹配与参照路径记录分别识别联合修订、同场支持及其影响传递。',
      7:'同场支持的分歧延缓作用通过参数、规模及跨拓扑检验；真实接触拓扑上的仿真与 85 个实验群体的留出预测分别检验结构适用性和密集参照的行为基础。该模型为研究高阶从众如何塑造意见簇、集体影响与群体智慧提供了统一的动力学描述。',
      8:'关键词　异步高阶从众；共同参照；影响分配；分歧持续；集体偏移；群体智慧',
      10:'一次需求预测或专家研判，往往始于分散的数值判断，随后通过先后发生、成员相互重叠的局部交流形成集体意见。同一个判断被另一人单独听到，或在同场得到其他人的相近判断支持，其影响可能不同。经典实验区分了群体压力与信息性影响（Asch，1956；Deutsch 和 Gerard，1955）；后续研究发现，社会影响既可能压缩分歧而损害准确性（Lorenz 等，2011），也能通过讨论和网络适应改善信息汇总（Navajas 等，2018；Becker 等，2017；Almaatouq 等，2020）。这些不同结果提出一个共同问题：多人互动如何让某些意见获得影响，这份影响何时成为群体智慧？',
      11:'群体智慧关注判断汇总为何能够接近真值，以及聚合优势如何随偏差和依赖关系变化（Galton，1907；Davis-Stober 等，2014；Larrick 和 Soll，2006）。知识互补也能提高群体解题表现（Hong 和 Page，2004）。本文聚焦有客观答案的数值判断，以群体均值的真值风险及相对基线的改善衡量互动带来的智慧增益。网络学习将聚合质量联系到影响权重（Golub 和 Jackson，2010），连续从众研究进一步表明，社会影响可能使判断朝意见空间中密集、流行的位置移动（Heinrich Mora 等，2025；Denton 等，2026）。初始分布也会改变准确性后果（Almaatouq 等，2022）。因此，流行性既需要区分人数与紧密度，也需要追踪它究竟把哪类判断放大。',
      12:'加权平均和有界信任模型解释了连续意见的趋同与分化（DeGroot，1974；Hegselmann 和 Krause，2002）；高阶网络把共同发生的多人互动表示为基本单元（Battiston 等，2020，2021；Majhi 等，2022）。单纯复形传染、高阶非线性共识和时序超图已展示联合互动对群体动力学的作用（Iacopini 等，2019；Neuhäuser 等，2020，2021），高阶有界信任与多数规则则研究距离约束和群体状态竞争（Hickok 等，2022；Schawe 和 Hernández，2022；Noonan 和 Lambiotte，2021）。本文聚焦其中一个具体机制问题：日常观察形成的流行性与当场成员的支持，如何共同改变候选意见成为参照的机会？这一选择与共享参照的联合修订，需要在同一事件过程中连接到群体影响和准确性。',
      13:'本文提出一种异步高阶共同参照从众模型。其核心是把从众写成事件内的集体更新规则：候选意见的参照概率随同场成员的相似支持改变，多名参与者再共享同一个随机参照进行修订。普通边和三人面表示两类互动，独立泊松时钟组织它们的发生时点；三元事件给出高阶作用的最小实现。参照胜算与交叉跳跃量分别刻画这一新机制的选择依赖和联合更新，均值及风险生成元给出相应的解析结果（表 1）。统一参与预算、逐节点暴露匹配和固定成对共现的 MATCH-A/B 设计，为机制比较提供受控条件。',
      14:'基于这一模型，本文检验分歧持续、集体偏移、影响分配与群体智慧四类群体效应。单场意见差收缩可以伴随更持久的双峰分歧；群体均值倾向于朝局部流行意见移动，主峰优势增强时位移总体扩大。紧密的偏差少数可获得超额参照机会，使分散的知情多数承受更高误差。群体智慧实验则显示，同场支持能够增强准确信号或共同偏差，其收益取决于被放大意见的准确性。上述结果共同展示新机制的群体后果，跨拓扑与规模仿真、真实接触结构及人类判断留出预测分别检验其适用范围和行为基础。'}
    for i,t in newfront.items():front.paragraphs[i].text=t
    front.save(SRC/'frontmatter.docx')
    changes=[dict(source='sections.json',old_index=m['old_index'],new_index=m['new_index'],before=old[m['old_index']],after=result[m['new_index']]) for m in mapping if old[m['old_index']]!=result[m['new_index']]]
    oldfront=Document(BASE/'frontmatter.docx')
    changes.extend(dict(source='frontmatter.docx',paragraph=i,before=oldfront.paragraphs[i].text,after=t) for i,t in newfront.items())
    (FOLDER/'block_map.json').write_text(json.dumps(mapping,ensure_ascii=False,indent=2)+'\n')
    (FOLDER/'changes.json').write_text(json.dumps(changes,ensure_ascii=False,indent=2)+'\n')
    (FOLDER/'revision_manifest.json').write_text(json.dumps(dict(date='2026-12-10',title=TITLE,source_blocks=len(result),added_model_comparison_tables=1,changed_source_records=len(changes),new_simulations=0,figure_order=['mechanism','disagreement','decomposition','drift','compact_minority','wisdom_boundary','human_judgments']),ensure_ascii=False,indent=2)+'\n')
    print('Applied model-first storyline:',len(changes),'source edits; one comparison table; no new simulations.')

if __name__=='__main__':main()
