"""Idempotent mentor revision: canonical names, theory and measured diagnostics."""
from pathlib import Path
from copy import deepcopy
import json,re
from docx import Document
from store import Store,ROOT
from network_names import display_text,label
SRC=ROOT/'manuscript/source';BASE=SRC/'baseline_teacher20261209';s=Store();used=[]
P=lambda t:dict(kind='p',text=t)
H=lambda t,n=2:dict(kind='h'+str(n),text=t)
E=lambda key,t:dict(kind='eq',key=key,latex=t)
F=lambda name,t:dict(kind='figure',name=name,width_mm=180,caption=t)
T=lambda cap,heads,rows,widths:dict(kind='table',caption=cap,headers=heads,rows=rows,widths=widths)
def one(kind,**q):
 r=s.one(kind,**q);used.append(dict(record_type=kind,filters=q,**{k:float(r[k]) for k in ['value','ci_low','ci_high']}));return r
def fmt(r,d=3,scale=1,sign=1):
 v=r.value*scale*sign;l=(r.ci_low if sign>0 else -r.ci_high)*scale;h=(r.ci_high if sign>0 else -r.ci_low)*scale
 return f'{v:.{d}f} [{l:.{d}f},{h:.{d}f}]'.replace('-','−')
old=json.loads((BASE/'sections.json').read_text());si=json.loads((BASE/'si_sections.json').read_text())
# Prose names change; backend identities, participant A/B/C and SI section letters do not.
def names(t):
 pairs=[('C 度匹配','AR'),('D 匹配','MATCH'),('D 环形','RING'),('环形 D','RING'),('度匹配随机 B','ER-CC'),('B 度匹配','ER-CC'),('无向度匹配随机图','ER 图团复形二维骨架'),('无向度匹配图','ER 图'),('D/B','RING/ER-CC'),('D、B','RING、ER-CC'),('D 和 B','RING 和 ER-CC'),('D 与 B','RING 与 ER-CC'),('D、B、C','RING、ER-CC、AR')]
 for a,b in pairs:t=t.replace(a,b)
 # Standalone legacy names occur only as network prose in these structured blocks.
 t=re.sub(r'(?<![A-Za-z0-9])([DBC])(?![A-Za-z0-9(（])',lambda m:{'D':'RING','B':'ER-CC','C':'AR'}[m.group(1)],t)
 # Restore supplement section letters, already distinct from network labels.
 t=t.replace('补充材料 ER-CC','补充材料 B').replace('补充材料 AR','补充材料 C')
 t=re.sub(r'^(ER-CC|AR)(\.\d+)',lambda m:('B' if m.group(1)=='ER-CC' else 'C')+m.group(2),t)
 t=t.replace('A/ER-CC','MATCH-A/B').replace('AR(t)','C(t)').replace('ER-CC−A','MATCH-B−MATCH-A')
 t=t.replace('ER-CC 的无向度匹配图','ER-CC 的 ER 图').replace('反馈重连 AR','AR')
 return t
for collection in [old,si]:
 for b in collection:
  for k in ['text','caption']:
   if k in b:b[k]=names(b[k])
  if b['kind']=='table':b['rows']=[[display_text(names(str(v))) for v in row] for row in b['rows']]
# Build model retaining tested rates and update rules.
main=deepcopy(old[:35])
main[0]=H('2　高阶共同参照的连续从众模型',1)
main[1]=P('模型将互动结构、事件时点和参照选择分开：普通边与三人面规定参与者，独立泊松时钟组织异步事件，观察范围内的意见密集度及同场支持共同决定本场参照。图 1 在相同会前状态下比较纯成对、无支持高阶和有支持高阶更新。')
main[2]=F('Fig1_mechanism_design','图 1　高阶共同参照的事件机制。a，纯边方案 P：成对事件按局部密集度选择参照。b，混合方案 M0：三人共享一次参照抽样，但关闭同场支持。c，M2 在相同三人名单与会前状态下增加同场支持，使相近意见获得额外选择优势。顶部时线表示边、面事件由独立泊松时钟先后触发；同一时刻只处理一场事件。节点下方为状态值 x，独立柱形为选择概率 p，金色环为抽取的参照。示例取 β＝5、h＝0.10、μ＝0.25、局部离散度 (0.02,0.08,0.10)，共用参照随机数 u＝0.40。状态与概率均由式（4）—（6）计算，仅为机制示例。')
main[4]=P('设 V＝{1,…,N} 为成员集合，E 为普通边集，F 为三人面集；每个面包含三名成员，且其边界三条边均属于 E。因此 (V,E,F) 是只保留到二维的单纯复形。普通边给出成对事件机会，面给出共同发生的三人事件机会；图中的闭合三角形只有被纳入 F 才触发高阶事件。本文以三元事件实现最小高阶互动。成员 i 的连续意见为 xᵢ(t)∈[0,1]。')
main[7]=P('观察名单为空时令 dᵣ＝0。本文的“流行性”指候选意见在固定日常观察范围中的局部密集程度，以较低的近邻离散度衡量；它由意见距离和观察样本共同决定。人数占比较高和意见簇较紧密都可能提高局部密度，二者并不等价。初始全局主峰 c₀ 仅作为群体方向分析的代理。事件名单 G 决定谁当场更新，观察名单 Sᵣ 提供参照候选者的日常信息，两者分别记录。')
main[16]=P('独立时钟的叠加几乎必然没有同时事件。给定相同的有序事件和参照随机数，连续时间过程与其标记事件链产生相同的逐事件状态；时钟规定固定期限内的事件数量及其时点。异步组织与高阶机制共同构成模型，后文对照识别该框架内的事件规模和同场支持作用。')
main[23]=P('其他节点在该时刻保持原值。参照者也服从式（6），故其本场意见不变；所有在场者共同读取会前状态。任意两名参与者的差值缩为会前的 1−μ 倍，全体意见保持在初始凸包内。该局部收缩不推出全体节点方差逐场下降。一次事件修订会改变后续事件的评分，形成状态相关的连续时间过程。β 调节日常局部从众，γ 调节同场支持，h 是支持相似度半径；μ 同时控制单步位移和跳跃二阶项，不能一般化为单纯的时间缩放。')
# Remove dense numerical example; retain it in SI.
main[27]=P('当额外成员更接近 j 时，其支持可抵消乃至逆转 j 的局部密集度劣势。因此，同场成员组合不仅改变互动人数，还改变候选者的相对胜算。该选择效应由 M2−M0 识别；数值胜算核验见图 S1b。')
at=next(i for i,b in enumerate(main) if b.get('text','').startswith('2.5'))
main[at:at]=[P('共同参照还引入区别于独立成对更新的联合跳跃。对面 f＝{i,j,k}，定义该事件对 i、j 的瞬时交叉跳跃量 Γ；只有参照为第三位成员 k 时，i、j 才同时改变，因此'),
 E('cross_jump',r'\Gamma_{ij}^{(f)}(x)=\lambda_2\,\mathbb E[\Delta x_i\Delta x_j\mid f,x]=\lambda_2\mu^2p_k(f,x)(x_k-x_i)(x_k-x_j).'),
 P('独立成对共同参照事件每次至多改变一人，其瞬时交叉跳跃量为零。式（8）识别本模型的共同事件结构；M0 已具有这一联合性，γ 则改变其参照分布。第三位成员处于另两人同侧之外或两者之间时，交叉项可正可负。该区别针对给定更新类别，不意味着所有成对模型均无法匹配一阶均值行为。')]
main += [P('单场均值跳跃还满足意见范围上界'),E('range_bound',r'|\Delta m_G|\leq\frac{\mu|G|}{N}\left(\max_{i\in G}x_i-\min_{i\in G}x_i\right).'),P('在场意见完全相同时，本场不产生均值位移；存在局部分歧则不保证产生定向漂移。全局检出簇数减少后，单簇内部仍有意见差异，式（11）仍允许位移。分歧持续和集体偏移因此是同一更新机制的不同群体结果。')]
main += [H('2.6　影响分配、群体智慧与风险分解'),
 P('本文以群体判断的准确性定义群体智慧：群体判断取全体意见均值 m，固定客观真值为 θ，风险取 R(θ)＝E[(m(T)−θ)²]，并评价其相对明确基线的改善。这与社会影响和网络学习研究中的集体估计准确性相衔接（Lorenz 等，2011；Becker 等，2017；Golub 和 Jackson，2010）。意见分布向真值集中、个体意见趋同以及跨任务判断稳定分别是不同性质。其他语境中的集体解题能力或准确共识不直接替代本文的风险定义。'),
 P('路径层面，终点均值是所有初始意见的凸组合。沿已实现的参照路径传播初始类别的 0/1 标签，即可计算该类别在终点判断中的影响权重 W；标签不进入评分，也不改变意见。完整矩阵表达及其状态依赖性见补充材料 A.4。因而人数份额、被抽为参照的份额及最终路径权重可以分别比较。'),
 P('令 M 为模型的终点均值，A 为同场平均更新 Mean 的终点均值。Mean 逐事件保持群体均值，故 A＝m₀。相对风险为'),deepcopy(old[40]),
 P('式（12）使同一批终点对评分真值的风险差呈一次关系。它包含系统偏移与跨任务波动；同一任务的节点方差是另一指标。本文以智慧增益 G＝RMean−R模型＝−ΔR 为主效应，正值为收益，负值为代价。改变评分真值的结果用于解释风险几何；主要条件性证据来自固定真值、改变信息结构的实验。'),
 P('为把微观更新连接到风险，记 e(x)＝(m(x)−θ)²。由单次跳跃的平方展开，风险生成元可精确分成'),
 E('risk_generator',r'\mathcal Le(x)=2(m-\theta)\mathcal Lm(x)+Q(x),\qquad Q(x)=\sum_G\lambda_G\,\mathbb E[(\Delta m_G)^2\mid x].'),
 P('第一项衡量平均漂移是否朝向真值；非负的 Q 汇总随机事件跳跃的二阶贡献，包括事件类型、成员及参照的随机性。Dynkin 公式给出随机初值下的有限时间关系'),
 E('dynkin',r'\mathbb E[e(x(T))]-\mathbb E[e(x(0))]=2\mathbb E\!\int_0^T(m-\theta)\mathcal Lm\,dt+\mathbb E\!\int_0^TQ(x)\,dt.'),
 P('平均判断只有在漂移纠正误差的贡献超过跳跃代价时才提高准确性。Random 的条件均值漂移为零，但其平方误差在期望上不减；Mean 的均值与其误差逐场保持。相同漂移的方向在真值两侧会产生相反的准确性后果。完整证明及数值风险预算见补充材料 A.3 。')]
# Methods: preserve actual parameters, strengthen construction and operational metrics.
methods=deepcopy(old[42:72])
methods[2]=P('主网络为环形骨架高阶网络 RING 与 ER 图团复形二维骨架 ER-CC。主配置 N＝300，各 30 张独立网络、每网 20 个配对任务；参数、分布、信息结构及三种合成拓扑扩展采用同一重复层级。规模检验另含 N＝1000、2000。AR 动态扩展与有向较密配置保留原 12 网层级。接触拓扑和人类实验的统计单位分别说明，复用轨迹及种子不计为额外独立重复。')
methods[3]['caption']='表 1　N＝300 两种主网络的实际结构。RING 为精确值，ER-CC 为 30 张独立图的平均。覆盖率为至少属于一个面的节点比例；两种网络仅对齐期望平均边度。'
methods[3]['rows'][0][0]='RING';methods[3]['rows'][1][0]='ER-CC'
methods[3]['widths']=[.18,.17,.17,.16,.16,.16]
methods[4]=P('ER-CC 先按 p＝7/(N−1) 独立生成无向 ER 图，再将全部三节点团填为面。它是图团复形的二维骨架（Kahle，2009），并非独立抽取面再补齐边界的随机单纯复形生成模型（Iacopini 等，2019）。因此它与 RING 的边度序列和面度并不相同。ER-CC-dense 为归档有向观察配置：弧概率为 0.2，讨论边取其无向投影。')
methods[5]=P('RING 将环距离 1、2、3 的节点连接，再加入不与这些边重合的随机完美匹配；仅指定连续三个节点为面，每节点边度 7、面度 3。MATCH-A/B 则是独立的六人块匹配设计，固定普通边及名单层面的成对共现次数，用来识别同场组合，而非 RING 的名单变体。完整构造见补充材料 B.1、B.5 和图 S2、S3。')
methods[6]=P('静态跨结构比较包括 RING、ER-CC、SW-CC、SBM-CC、PA-CC、HS 和 HOSP 七组。前三种补充合成网络分别为重连并补边的小世界图、四社区随机块图、优先连接并补边的异质图，再填入全部三节点团；统称 CC 时均只使用到二维。HS、HOSP 来源于高中和医院接触记录：边为至少一次观测接触，面为三条接触在同一 20 秒窗同时出现的三元组，再取观测期并集。HS 有 327 节点、5,818 边和 2,370 面，HOSP 有 75 节点、1,139 边和 703 面（Mastrandrea 等，2015；Vanhems 等，2013）。各固定观测拓扑运行 240 个独立配对任务。接触共现用于构造事件机会，模拟意见和参照支持由模型生成。')
methods[9]['text']=methods[9]['text'].replace('真值取生成分布的理论均值或众数，分别用同一批轨迹评分。','固定真值的信息结构实验另行设计；对生成分布均值或众数的重评分作为补充风险解释。')
timing_paragraph=P('逐任务时序分析使用唯一主峰的不等高双峰初值，按每条轨迹首次检出少于两簇的时点，将有符号定向位移分为此前和此后两段，保持其和等于总位移。首次检出减少之后允许重新检出多个簇。两主网络、M0/M2 的 2,400 条轨迹以完全相同随机输入重放，终点核验后纳入原任务分析；不增加独立样本，也不以该分段估计因果中介作用。')
# The removed parameter-validation paragraph is retained after statistical definitions.
methods.insert(19,timing_paragraph)
# append metrics at end of methods
methods += [P('紧密度审计区分两种反转：少数群体的终点路径权重 W＞0.5，以及终点均值从更接近多数中心转为更接近少数中心。后者受初始簇内波动影响，与权重过半分别报告。未观察到的事件报告为样本内发生率 0，不把退化的重采样区间解释成总体不可能发生。'),
 P('有限规模—时间检验固定 RING、真值 0.5、知情者比例 0.6、共同偏差 0.2，将噪声比从 1.4 至 2.2 以 0.1 递增，γ 取 0、2，N 取 300、1000、2000，每配置 10 网×20 任务；每条轨迹运行至 T＝80，同路径观察 T＝20、40、80，共 10,800 条轨迹。边界由相邻噪声比在对数轴上插值，区间按网络分块。终点分布先按任务共同偏差符号对齐；另记录准确共识联合事件：|m−θ|≤0.02 且节点标准差≤0.02，0.01、0.04 为敏感性阈值。该联合事件是操作性扩展，收益过零本身不定义为相变。')]
main += methods
# Replace results as coherent evidence chain; old numbers remain measured.
main += [H('4　结果',1),H('4.1　联合修订加快合并，同场支持延长分歧'),deepcopy(old[74]),deepcopy(old[75])]
main[-2]['caption']='图 2　同场支持延长双峰分歧持续。a、b，RING 的 M0、M2 平均意见密度，共享单色蓝色标；虚线为多簇任务比例降至一半的时点。c，M2−M0 密度差。d、e，RING、ER-CC 中五类方案的多簇任务比例。f，同场支持对累计共存时间 L 及首次少于两簇时点的增量，括号为相对变化；每配置 30 网×20 任务，区间为网络分块 95% 区间。图中密度和曲线显示至 t＝10，统计量计算至 T＝20。'
main += [F('Fig3_mechanism_robustness','图 3　参与暴露匹配下的机制分解与规模检验。a，七组静态结构的联合修订 M0−P*、同场支持 M2−M0 和净效应 M2−P*；每节点期望参与率由 P* 匹配。b，两主网络在 N＝300、1000、2000 的支持增量。合成网络每配置 30 网×20 任务；HS、HOSP 各一个固定接触拓扑、240 配对任务。区间在各自的网络或任务层级计算。'),deepcopy(old[77]),deepcopy(old[78])]
main += [H('4.2　局部流行性转化为定向集体影响'),deepcopy(old[80]),deepcopy(old[81]),deepcopy(old[82]),deepcopy(old[83]),deepcopy(old[84])]
for b in main:
 if b.get('name')=='Fig4_collective_drift':b['caption']='图 4　朝初始主峰的集体偏移。a、b，均值均为 0.5、主峰分居均值两侧的右偏和不等高双峰生成分布。c，不等高双峰主峰份额与定向位移的剂量关系，内嵌为以初始主峰—样本均值间距归一化的位移。d、e，两种初值下局部从众、同场支持与完整组合的位移贡献，各轴独立设定量程。颜色及形状区分 RING、ER-CC；30 网×20 配对任务，区间为网络分块 95% 区间。完整密度场及差值见图 S8。'
main += [P('逐轨迹时序重放表明，首次少于两簇并不结束集体偏移。不等高双峰的 M2 中，RING 在该时点前后的定向位移分别为 0.0027 [0.0025,0.0028] 和 0.0091 [0.0087,0.0094]，ER-CC 为 0.0028 [0.0027,0.0029] 和 0.0086 [0.0082,0.0089]。多数累积位移发生在首次检出簇数减少之后，此时节点方差仍为正（表 S4）。这一时序结果对应式（11）的局部意见范围条件；不将累计共存时间 L 作为位移的充分条件。')]
main += [H('4.3　准确性对齐决定智慧收益与代价'),P('关键问题是获得额外影响的判断是否纠正原有误差。固定真值的信息结构实验中，知情者围绕真实答案，无信息者共享偏差；改变知情者比例及共同偏差，让流行性与准确性由信息结构内生形成（图 5）。Mean 保持初始群体均值，为所有相对收益提供统一基线。'),
 F('Fig5_wisdom_alignment','图 5　固定真值下的智慧收益—代价边界。a，向流行意见移动可能纠正或加重原有误差的概念图；A₀ 衡量初始主峰相对均值的准确性，仅为代理。b、c，RING、ER-CC 的相对智慧增益 G/MSE₀，客观真值固定为 0.5，黑线为有效网格的零增益插值线。b＝0 列的基线风险接近零，斜线遮罩省略相对幅度。d，共同偏差 b＝0.2 的切片，网络由颜色/标记区分，M0/M2 由虚/实线区分。蓝色为收益，红色为代价；每单元 30 网×20 任务。'),deepcopy(old[90]),
 P('参照偏向改变平均漂移及其随机跳跃，式（13）—（14）把两者共同映射为风险。初始主峰的相对准确性 A₀＝(m₀−θ)²−(c₀−θ)² 是易解释的起点；实际智慧后果仍取决于整个参照路径及位移，不能仅以一个初始峰值位置判定。对同一批终点改变 θ 的一次风险曲线及四组端点评分见图 S9、表 S3；固定真值实验是收益与代价的主要证据。'),
 T('表 3　固定真值的信息结构实验。增益以保持初始群体均值的 Mean 为基线，以其风险 MSE₀ 归一化；负值表示代价。b＝0.2，γ＝2，各配置 30 网×20 任务。',['信息条件','RING 增益（%）','ER-CC 增益（%）'],[
 ['知情者 70%，等噪声','29.3 [28.5,30.0]','26.0 [25.1,26.9]'],['知情者 20%，等噪声','−13.4 [−13.7,−13.0]','−11.7 [−12.0,−11.4]'],['知情者 60%，噪声比 0.25','22.1 [21.5,22.8]','19.2 [18.5,20.0]'],['知情者 60%，噪声比 4','−37.2 [−38.4,−36.0]','−35.7 [−36.8,−34.5]']],[.38,.31,.31])]
main += [H('4.4　紧密少数的超额影响与收益边界'),deepcopy(old[92]),deepcopy(old[93]),deepcopy(old[94]),deepcopy(old[95])]
main[-3]['caption']='图 6　意见紧密度使影响力偏离人数份额。a、b，知情者占 60% 时两个噪声比的生成分布，偏差少数占 40%；图示取共同偏差为正。c，同一人数份额下的相对智慧增益；d，t≤2 高阶事件中来自偏差少数的实际参照份额，点线为同批候选参与份额。e，偏差少数在终点判断中的路径权重，水平线分别为其人数份额 0.4 和权重过半 0.5。f，知情者占 40% 的对照表明紧密度并不单独保证智慧收益。RING、ER-CC 各 30 网×20 配对任务，阴影为网络分块 95% 区间；M0/M2 由线型区分。'
main += [P('影响权重审计进一步区分“超额影响”和“主导反转”。在知情者占 60%、噪声比为 4 的 M2 条件中，占 40% 的偏差少数在 RING、ER-CC 的终点权重分别达到 42.86 [42.74,42.97]% 和 42.64 [42.47,42.79]%，明显超过人数份额，但均未达到 50%。两网各 600 个任务中均未观察到权重过半；终点由更接近多数中心转为更接近少数中心的比例分别为 20.5 [17.2,23.7]% 和 18.7 [16.0,21.5]%（表 S5）。因此悖论在于分散的知情多数仍承受显著准确性损失，而非多数任务中少数群体取得终点主导。'),deepcopy(old[96]),
 P('新增有限规模—时间检验共 10,800 条 RING 轨迹。M2 的收益边界在 T＝20 时，N＝300、1000、2000 分别约为噪声比 1.82、1.84、1.84；至 T＝80，分别为 1.82 [1.76,1.88]、1.84 [1.78,1.90]、1.85 [1.82,1.89]。边界跨规模和期限存在，邻域斜率随规模没有持续变陡，按偏差方向对齐的终点分布也未显示相应的双稳态分离（图 S13）。在本检验范围内，这是一条可复现的智慧收益—代价边界，尚不构成严格相变的证据。'),
 P('风险预算的数值检验与式（14）一致：在三个规模、γ＝0/2 的代表切片中，实际风险变化减去漂移项与跳跃二阶项后的残差区间均包含零。与此同时，预设严格阈值下的准确共识联合事件在本次有共同偏差的局部扫描中未发生。这说明相对群体智慧改善与达到准确共识是不同目标，不能由收益过零推断准确共识的涌现。')]
main += deepcopy(old[97:107])
# References and plot relationships in old results need final locations.
for b in main:
 t=b.get('text','')
 t=t.replace('图 3c、d','图 S12').replace('图 3e','图 3b').replace('图 3f','图 S2').replace('图 3b、S2','图 3a、S2').replace('（图 3b）。关闭支持','（图 3a）。关闭支持').replace('图 5f','图 5d')
 if t.startswith('图 S2 同时报告') or '图 S2 同时报告覆盖率' in t:t=t.replace('图 S2 同时报告覆盖率、平均面度与效应','图 S2 同时报告覆盖率、平均面度与效应')
 if t.startswith('支持增量覆盖宽参数范围'):t=t.replace('图 S12','图 S12',1)
 if 'B 的' in t:t=t.replace('B 的','ER-CC 的')
 if '两处评分点均呈现众数误差下降' in t:pass
 if t:b['text']=t
main += [H('5　讨论',1),
 P('本文的模型贡献是将日常观察中的连续从众、事件内同场支持和共同参照修订结合为统一的连续时间过程。与既有向流行而非平均意见从众的研究相比，新增机制明确了支持由哪些同场成员提供、多个成员如何共享一次参照，以及这些状态相关的事件怎样累积影响。参照胜算、交叉跳跃量和风险生成元分别刻画选择偏向、联合性及准确性后果，使模型贡献与其群体现象形成对应。'),
 P('同场支持延长双峰分歧持续，与局部意见差逐场收缩可以并存。七组静态结构的暴露匹配对照显示，联合修订促进合并，同场支持则延缓合并；净效应由两者的相对幅度决定。MATCH-A/B 进一步固定边和成对共现来识别同场组合的独立作用。此结论也与高阶有界信任及多数规则研究形成互补：那些模型分别强调交互资格、群体阈值和离散状态竞争，本文强调连续状态下的概率参照选择（Hickok 等，2022；Schawe 和 Hernández，2022；Noonan 和 Lambiotte，2021）。'),
 P('群体智慧最关键的条件是实际获得影响的意见与准确性是否对齐。固定真值实验表明，同一参照偏向既可汇聚准确信号，也可放大共同偏差；紧密度审计把人数、参与机会、实际参照和终点权重分别测量。偏差少数无需取得一半以上的路径权重，也能增加群体误差。相反，一个靠近真值的初始全局主峰并不保证成功，因为进入动力学的是分布在各观察名单和事件中的局部支持。对齐应理解为实际影响路径的属性，初始众数只是便于解释的代理。'),
 P('分歧持续与集体偏移由同一机制产生，却不等同于“维持分歧必然提高智慧”。逐轨迹分析显示，检出簇数减少后仍有大量位移；风险分解又要求位移的纠偏贡献抵消跳跃代价。实践上，更有价值的是让准确判断在交互中取得影响，并同时检查群体偏差和意见分散，而非仅追求意见一致、人数多数或意见簇的紧密。'),
 P('真实接触结构上的仿真与真实判断行为的检验提供不同层面的支持。HS/HOSP 的同时接触三元组用于规定可发生的共同事件，判断和支持是模拟变量。人类实验使用原有网络中的实际可见对象进行留出预测；密集参照优于普通平均及两类距离加权，与中位数接近。当前数据未同时记录本文所需的逐场共同成员与连续时点，因此行为检验支持密集、稳健居中的参照特征，高阶支持强度则由机制对照识别。'),
 P('进一步工作可把同场事件推广到四人及以上，用含共同成员、时点和真值的行为记录校准 γ，并在同等预算下比较同步与异步。有限规模—时间检验已将智慧边界与相变判断分开；后续若研究临界涌现，应继续结合极限行为和动力学理论。当前结果的共同含义是，高阶结构通过影响分配改变群体结果，而流行意见的力量与其真实性需要分别检验。'),
 H('6　结论',1),P('本文提出带有独立泊松触发和统一参与预算的高阶共同参照从众模型。同场支持跨多种结构延长双峰分歧持续，并将局部流行性累积为定向集体偏移；暴露匹配分离了联合修订促进合并与支持选择延缓合并的作用。固定真值的信息结构实验及紧密度审计表明，群体智慧取决于获得影响的意见是否准确，分散的知情多数也可能因紧密偏差少数的超额影响而受损。真实接触拓扑上的机制复现与人类判断中的留出预测，为这一影响分配视角提供了结构和行为两方面支持。'),
 H('数据与代码可用性',1),P('代码与数据说明随补充材料提供，尚未归档 DOI。复现包包含原动态内核、独立诊断模块、固定参数与种子、统一数值长表、逐任务终点、全部绘图脚本、LaTeX 源码及名称映射。公开判断数据来源为 Almaatouq 等（2020）及 Harvard Dataverse（10.7910/DVN/EOYZKH，版本 7.1，CC0）；接触记录来源为 SocioPatterns，保留相应署名、非商业和相同方式共享条款。文稿组织及可视化代码使用 AI 辅助，所有统计图由真实数据和可复现脚本生成；机制图为公式驱动的可编辑矢量示意，不作为实验观测。'),dict(kind='references')]
# Main equation references: map established keys, not arbitrary numbers.
oldnum={i+1:b['key'] for i,b in enumerate([b for b in old if b['kind']=='eq'])}
newnum={b['key']:i+1 for i,b in enumerate([b for b in main if b['kind']=='eq'])}
# Old copied text only must be remapped; new paragraphs already use final numbers.
oldtexts={b.get('text') for b in old if 'text' in b}
for b in main:
 if b.get('text') in oldtexts:
  b['text']=re.sub(r'式（(\d+)）',lambda m:('补充材料 A.4 的路径分解' if oldnum.get(int(m.group(1)))=='weights' else '式（'+str(newnum[oldnum[int(m.group(1))]])+'）'),b['text'])
# Explicitly rewritten model paragraphs referencing inherited numbering.
for b in main:
 if b.get('text','').startswith('式（9）中'):b['text']=b['text'].replace('式（9）','式（10）')
# SI prose and complete proofs.
si[1]=P('本补充材料对应正文七幅主图。RING/ER-CC 主分析、参数扩展和紧密度审计按 30 张独立网络分块；AR 归档结果按原 12 网层级报告。新增边界检验各规模采用 10 网×20 任务，延长同一条轨迹观察期限。图中误差效应统一为智慧增益；不同批次、同路径检查点及重放任务不合并为独立样本。')
si[2]['caption']='表 S1　网络与方案定义。网络代码与标准显示名之间的完整映射随复现包提供。'
si[2]['rows'][:3]=[['主网络','RING / ER-CC','环形指定面 / ER 图团复形二维骨架；仅期望平均边度对齐。'],['扩展拓扑','SW-CC / SBM-CC / PA-CC','小世界、社区与优先连接补边图的二维团复形。'],['动态及接触','AR / HS / HOSP','反馈重连 / 高中接触 / 医院接触；MATCH-A/B 为单独匹配设计。']]
si[5]=P('式（5）的分母在概率比中消去，对称核使候选者 i、j 互相提供的支持抵消，第三位成员的支持差给出正文式（7）。将所有在场成员在式（6）中的增量求和，得到正文式（9）；再对参照和事件速率取平均，得到正文式（10）。正文式（8）由参照 i、j、k 三种情况逐一计算；独立成对共同参照每场仅一个意见可能变化，故该类别的交叉跳跃为零。')
# Avoid Q clash with risk jump budget.
for b in si:
 if b['kind'] in ['eq','display']:b['latex']=b['latex'].replace(r'\Delta Q',r'\Delta H').replace('V=Q-m^2','V=H-m^2')
si[8]['text']=si[8]['text'].replace('全体总体方差 V','记 H 为全体意见平方的平均，全体总体方差 V')
si[19]=P('Mean 每场所有成员增量之和为零，故其均值逐场守恒。Random 的条件参照期望为本场均值，故均值为鞅，但二阶跳跃项非负。对任意事件，e(x＋Δx)−e(x)＝2(m−θ)Δm＋(Δm)²；按事件速率和参照概率求和，得正文式（13）。状态有界、总事件速率有限，相关函数与生成元可积，应用 Dynkin 公式即得正文式（14）。固定拓扑按给定图条件化；AR 在各重连区间分段，或把网络与确定性重连时点并入联合过程。随机初值时左右初、终风险均取期望。')
si.insert(20,P('固定同一批终点时，对 (M−θ)²−(A−θ)² 展开得到正文式（12）；风险线的过零点为 E[M²−A²]/(2E[M−A])，条件是分母不为零。对于漂移—跳跃预算，诊断内核在每个实际发生的事件标记上对参照作条件平均并累加；这些标记和是积分的无偏估计，其等式成立于期望而非逐轨迹。节点意见方差与跨任务均值方差分别报告。'))
si.insert(21,H('A.4　已实现路径的影响权重'))
si.insert(22,deepcopy(old[37]))
si.insert(23,P('每场 Aₛ 为非负行随机矩阵，故所有 wᵢ 非负且和为 1。w 依赖状态相关的实际参照路径，不能用静态节点度替代，也不是对初值微扰的导数。传播类别标签 zᵢ(0)∈{0,1} 并取终点平均，给出 W＝∑ᵢwᵢzᵢ(0)。类内初值不相同时，W＞0.5 与终点靠近该类中心不是同一事件。'))
for b in si:
 t=b.get('text','')
 if t.startswith('当前 30 网批次中'):b['text']=t.replace('当前 30 网批次中，对齐布局 γ＝2 时 MATCH-B−MATCH-A 的高初值群影响权重为 22.55 [22.28,22.83] 个百分点。','γ＝2 的对齐布局中，MATCH-B 的高初值群权重较 MATCH-A 增加 22.55 个百分点，95% 区间为 [22.28,22.83]。')
 if t.startswith('AR 每 2'):b['text']=t.replace('AR 度匹配','AR')
 if t.startswith('正文补充材料') or t.startswith('本文补充材料'):pass
 if t.startswith('主图的绘图数据'):b['text']='所有统计图只读取统一长表或其带查询清单的 CSV 导出，原始数值、区间与符号由程序核对。主、补充图统一采用顺序蓝密度图及零中心 RdBu 差值图；分类色用于网络和方案，不编码正负。正文子图字母为 9.5 pt 小写，图中文字使用与 Arial 度量兼容的 Liberation Sans。概念图标明为示意，数值示例从公式计算。'
 if b.get('kind')=='table' and b['caption'].startswith('表 S5'):b['caption']=b['caption'].replace('表 S5','表 S2',1)
 if b.get('kind')=='table' and '合成网络的生成参数' in b['caption']:
  for row,k in zip(b['rows'],['RING','ER-CC','SW-CC','SBM-CC','PA-CC']):row[0]=k
  b['widths']=[.15,.45,.13,.13,.14]
 if '面 B' in t:b['text']=t.replace('面 B','MATCH-B').replace('面 A','MATCH-A')
# Passive diagnostics and replay identity remain separate from scientific updates.
idx=next(i for i,b in enumerate(si) if b.get('text','').startswith('B.4'))
si.insert(idx,P('新增边界诊断通过六组状态、事件数及暴露的逐项相等核验；10,800 条长轨迹中与旧紧密度批次共享的 800 个 T＝20 终点最大差为 0。原 0—20 时间段使用既有随机流，20—80 使用独立延续流，因此扩展期限不改变既有前缀。2,400 条不等高双峰重放的终点最大差小于 10⁻¹⁴。原动态内核及原网络生成器的内容哈希保持不变。'))
# Insert detail tables before graphical SI pages.
at=next(i for i,b in enumerate(si) if b.get('text')=='补充图 S1')
truth=deepcopy(old[89]);truth['caption']=truth['caption'].replace('表 3','表 S3',1);truth['widths']=[.30,.35,.35]
timing=[]
for pr in ['d_ring','b_degree7']:
 for sch in ['M0','M2']:
  timing.append([label(pr)+' / '+sch]+[fmt(one('timing_estimate',cohort='primary30_replay',profile=pr,scheme=sch,metric=m),4) for m in ['before_loss','after_loss','loss_node_variance']])
minor=[]
for pr in ['d_ring','b_degree7']:
 minor.append([label(pr)]+[fmt(one('minority_audit',cohort='noise30',profile=pr,informed=.6,noise_ratio=4,gamma=2,metric=m),2,scale=100) for m in ['minority_weight','endpoint_reversal']]+['0 / 600'])
probe=[]
for n in [300,1000,2000]:
 probe.append([str(n)]+[fmt(one('probe_crossover',cohort='transition_probe10',profile='d_ring',n=n,gamma=2,time=t,metric='risk_crossover'),3) for t in [20,40,80]])
si[at:at]=[H('补充分析：评分、时序与影响审计',1),truth,
 T('表 S4　不等高双峰逐轨迹时序分解。首次检出少于两簇时点前后有符号位移及该时点节点方差；每项为点估计及网络分块 95% 区间。两主网、两方案共 2,400 条同输入重放，无新增独立任务。',['网络 / 方案','此前位移','此后位移','检出合并时方差'],timing,[.22,.26,.26,.26]),
 T('表 S5　偏差少数的影响审计。知情者占 60%、噪声比为 4、M2；偏差少数占 40%。终点中心反转与路径权重过半分别定义；零计数只表示样本内未观察到。',['网络','少数权重（%）','终点中心反转（%）','权重过半计数'],minor,[.18,.28,.32,.22]),
 T('表 S6　RING 中 M2 的收益边界。各规模 10 网×20 任务，同一路径在三个期限观察；噪声比在对数轴上逐段插值。',['N','T＝20','T＝40','T＝80'],probe,[.10,.30,.30,.30]),
 P('准确共识采用预先固定的准确性与分散度联合阈值，不用于替换智慧增益。终点分布按各任务共同偏差符号对齐，以排除随机正负偏差引入的人为双峰。不同 N 下的边界位置、局部斜率和分布形状综合用于有限规模判断；此处未出现随规模持续锐化的证据，收益边界不能自动称作相变。')]
# Enrich parameter SI with former main gamma-h maps; seven/eight panels allowed in SI.
for b in si:
 if b.get('name')=='FigS9_wisdom_components':b['caption']='图 S9　评分真值的风险几何与误差分解。a、b，RING/ER-CC 的 M2 相对 Mean 的精确风险线与网络分块区间，方形标出风险过零点，实/虚垂线为初始主峰/理论均值。c、d，各机制的智慧增益随评分真值变化。e、f，M2 相对 Mean 的平方偏差、跨任务方差及总误差分解。评分改变不影响原轨迹。'
 if b.get('name')=='FigS2_network_and_contact_details':b['caption']=b['caption'].replace('覆盖率与平均面度，合成网络逐网绘制，每个固定接触拓扑只绘一项结构统计。','支持增量与实际面覆盖率，包含 ER-CC 的三个规模；点大小随平均面度增加，各固定接触拓扑只绘一项结构统计。')
 if b.get('name')=='FigS12_extended_parameter_maps':b['caption']+=' g、h，RING、ER-CC 的 γ×h 支持增量相图；默认条件以框标出。'
si += [H('补充图 S13',1),F('FigS13_boundary_diagnostics','图 S13　有限规模—时间及风险预算检验。a、b，T＝20、80 时 M2 的相对智慧增益随噪声比变化。c，收益边界随期限与规模的变化。d，过零邻域关于对数噪声比的绝对斜率，单位为百分点。e，T＝80、噪声比 1.8 的终点均值分布，先按共同偏差符号对齐。f，代表条件下实际风险变化、漂移贡献和非负跳跃贡献；各项为事件标记条件平均和的网络分块估计，恒等式在期望成立。三规模各 10 网×20 任务，γ＝0、2 共 10,800 条轨迹；多期限为同路径观察，区间非独立。')]
# SI table numbers are independent from figure renumbering.
# First-use order includes only figure citations, never tables or equation labels.
order=[]
for b in main:
 for token in re.findall(r'(?<!表 )(?<!表)S(\d{1,2})(?!\d)',b.get('text','')+' '+b.get('caption','')):
  n=int(token)
  if n not in order:order.append(n)
for n in range(1,14):
 if n not in order:order.append(n)
mapping={old:i+1 for i,old in enumerate(order)}
def renum(t):
 return re.sub(r'(?<!表 )(?<!表)S(\d{1,2})(?!\d)',lambda m:'S'+str(mapping[int(m.group(1))]),t)
# Compose original code numbering with prior printed SI numbering.
prior=json.loads((BASE/'supplement_map.json').read_text())['old_to_new']
composed={int(original):mapping[int(current)] for original,current in prior.items()};composed[13]=mapping[13]
figs={int(re.search(r'FigS(\d+)_',b['name'])[1]):b for b in si if b['kind']=='figure'}
si=[b for b in si if b['kind']!='figure' and not re.fullmatch(r'补充图 S\d+',b.get('text',''))]
for n in order:si += [H(f'补充图 S{n}',1),figs[n]]
for collection in [main,si]:
 for b in collection:
  for field in ['text','caption']:
   if field in b:b[field]=renum(b[field])
  if b.get('name','').startswith('FigS'):b['name']=re.sub(r'^FigS(\d+)_',lambda m:'FigS'+str(mapping[int(m.group(1))])+'_',b['name'])
# Explicit narrative corrections for remapped main figure panels.
for b in main:
 t=b.get('text','')
 t=t.replace('图 4f','图 4d、e').replace('小世界为 0.408','SW-CC 为 0.408').replace('社区为 0.677','SBM-CC 为 0.677').replace('优先连接为 0.078','PA-CC 为 0.078').replace('高中接触为 0.269','HS 为 0.269').replace('医院接触为 0.229','HOSP 为 0.229').replace('图 3a 的','匹配组的')
 if '图 3' in t and ('名单' in t or '22.55' in t):t=t.replace('图 3a', '图 S'+str(mapping[3])+'a')
 if t:b['text']=t
# Final front matter: five prose paragraphs each for abstract/introduction.
front=Document(BASE/'frontmatter.docx')
texts={0:'流行意见何时成为群体智慧？\n高阶从众中的分歧持续与集体偏移',1:'When Does Popularity Become Collective Wisdom?\nPersistence of Disagreement and Collective Drift under Higher-Order Conformity',
3:'现实群体判断形成于相互重叠的局部互动，流行意见获得影响的方式决定了意见如何分化，以及集体判断能否接近真实答案。',
4:'本文提出高阶共同参照的连续从众模型：成对与三人事件由独立泊松时钟触发，统一预期参与预算，以日常观察中的局部意见密集度和事件内同场支持共同选择参照，再由参与者读取同一会前状态并局部修订。',
5:'解析推导与多拓扑配对仿真揭示两种相反作用：联合修订促进意见合并，同场支持通过参照偏向延长双峰分歧持续，并使群体均值定向偏离简单平均、向流行意见移动。该支持增量在七组静态结构及两种主网络的 N＝300 至 2000 检验中保持为正。',
6:'固定真值的信息结构实验进一步给出群体智慧的收益—代价边界：被放大的意见准确时产生收益，含共同偏差时产生代价。紧密偏差少数可获得超出其人数份额的参照机会和终点影响，使分散的知情多数承受准确性损失；因此流行性与人数优势必须区分。',
7:'真实接触结构上的仿真复现机制方向，85 个真实实验群体的留出预测中，密集参照相对普通平均降低 8.2% 的个体修订预测误差。研究将分歧持续、集体偏移和群体智慧的条件性，统一联系到高阶互动中的影响分配。',
8:'关键词　高阶从众；共同参照；泊松事件；分歧持续；集体偏移；群体智慧',
10:'在专家研判、需求预测和公共决策中，群体意见往往经由先后发生、成员相互重叠的局部交流形成。一名成员的判断既可能得到另一人的响应，也可能在同一小组中受到多名相近意见者的共同支持。这些互动可以缩小在场分歧，却未必使群体迅速合并，也未必带来更准确的判断。社会影响既可能压缩意见差异而损害群体准确性（Lorenz 等，2011），也可能通过小组讨论或网络适应提高汇总质量（Navajas 等，2018；Becker 等，2017；Almaatouq 等，2020）。问题因而同时涉及意见如何取得影响、分歧持续多久，以及影响何时构成智慧。',
11:'本文以集体判断的真值误差及其相对基线的改善衡量群体智慧，并将其与意见一致性分开。经典网络学习关心影响权重如何决定信息聚合（Golub 和 Jackson，2010）；连续从众研究则表明，人们可能偏向意见空间中较密集、较流行的位置，而非直接采用算术平均（Heinrich Mora 等，2025；Denton 等，2026）。初始估计分布还会改变社会影响的准确性后果（Almaatouq 等，2022）。因此，人数占优、意见紧密和判断准确不能相互替代。本文聚焦其中最关键的关系：实际获得额外影响的意见是否与准确性对齐。',
12:'高阶网络能够明确表示多人共同发生的互动。既有工作已展示单纯复形中的社会传染、高阶非线性共识和时序作用（Iacopini 等，2019；Neuhäuser 等，2020，2021），有界信任和群体多数规则则分别研究距离资格与群体状态竞争（Hickok 等，2022；Schawe 和 Hernández，2022；Noonan 和 Lambiotte，2021）。仍需要解释的是，连续判断中的局部流行性怎样与同场成员支持共同决定概率参照，并经共同修订累积为集体偏移和准确性后果。仅把观察人数扩大，不能单独表述这些事件内的联合选择。',
13:'为此，本文提出由独立泊松时钟组织的高阶共同参照模型，以三元事件实现最小高阶互动。结构规定谁参与，时钟规定何时互动，参照规则规定一次互动如何修订；各方案按预期参与预算比较。模型保留日常观察名单上的局部密集度，在面事件中加入同场相似度支持，并让参与者共同读取会前状态。参照胜算、交叉跳跃量、均值生成元和有限时间风险分解连接微观机制与群体结果。逐节点暴露匹配分离联合修订和同场支持，固定成对共现的 MATCH-A/B 识别名单组合；固定真值的信息结构实验和真实行为留出预测分别检验准确性条件及微观参照。',
14:'本文得到三项相连的发现。第一，局部收缩与全局分歧持续可以并存：联合修订加快合并，同场支持则延缓合并，后者跨七组静态结构与三种主网络规模得到复现。第二，连续从众将局部流行性转化为朝主峰的系统位移，其强度随初始主峰优势上升而增加。第三，同一影响放大既可能带来智慧收益，也可能放大共同偏差；紧密偏差少数虽未取得多数终点权重，仍可使分散的知情多数受损。真实接触拓扑和人类判断记录提供结构与行为两方面的检验。论文据此把群体智慧的条件性归结为准确性与实际影响的对齐，并以规模和期限诊断明确收益边界的含义。'}
texts[14]=texts[14].replace('三种主网络规模','两种主网络的三个规模')
for i,t in texts.items():
 p=front.paragraphs[i]
 for r in list(p.runs)[1:]:r._r.getparent().remove(r._r)
 if p.runs:p.runs[0].text=t
 else:p.add_run(t)
front.save(SRC/'frontmatter.docx')
(SRC/'sections.json').write_text(json.dumps(main,ensure_ascii=False,indent=2)+'\n')
(SRC/'si_sections.json').write_text(json.dumps(si,ensure_ascii=False,indent=2)+'\n')
(ROOT/'data/supplement_map.json').write_text(json.dumps(dict(old_to_new=composed,first_use_prior_order=order,prior_to_new=mapping),indent=2)+'\n')
ledger=json.loads((ROOT/'data/manuscript_numbers.json').read_text());ledger += used
unique={(v['record_type'],json.dumps(v['filters'],sort_keys=True)):v for v in ledger};ledger=list(unique.values())
(ROOT/'data/manuscript_numbers.json').write_text(json.dumps(ledger,ensure_ascii=False,indent=2)+'\n')
(ROOT/'data/teacher_manuscript_revision.json').write_text(json.dumps(dict(status='implemented',date='2026-12-09',main_equations=len(newnum),main_figures=7,si_figures=13,si_equations=sum(b['kind']=='eq' for b in si),si_first_use=order,focus='model innovation; persistence; drift; wisdom alignment',additional_probe_trajectories=10800,replayed_existing_tasks=2400,network_names='canonical aliases, immutable scientific identifiers'),ensure_ascii=False,indent=2)+'\n')
print('Rewritten',len(main),'main blocks;',len(si),'SI blocks;',newnum,'SI order',order)
