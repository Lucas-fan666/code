"""Add relevant citations and make the model's provenance explicit; no simulations."""
from pathlib import Path
import copy,json,re
from docx import Document

ROOT=Path(__file__).resolve().parents[1]
DIR=ROOT/'reference_revision_20261210'
BASE=DIR/'baseline'
AUTHORS={
 'DeGroot':'DeGroot','Friedkin 和 Johnsen':'Friedkin','Deffuant':'Deffuant','Hegselmann 和 Krause':'Hegselmann',
 'Castellano':'Castellano','Henrich 和 Boyd':'Henrich','Efferson':'Efferson','Deutsch 和 Gerard':'Deutsch',
 'Asch':'Asch','Latané':'Latane','Luce':'Luce','Gillespie':'Gillespie','Holme 和 Saramäki':'Holme',
 'Masuda 和 Rocha':'Masuda','Gilbert':'Gilbert','Watts 和 Strogatz':'Watts','Newman 和 Watts':'Newman',
 'Barabási 和 Albert':'Barabasi','Holland':'Holland','Battiston':'Battiston','Benson':'Benson','Majhi':'Majhi',
 'Galton':'Galton','Hong 和 Page':'Hong','Larrick 和 Soll':'Larrick','Davis-Stober':'DavisStober',
 'Moussaïd':'Moussaid','Madirolas 和 de Polavieja':'Madirolas','Jayles':'Jayles','Kao 和 Couzin':'Kao',
 'Centola 和 Macy':'Centola','Centola':'Centola','Cattuto':'Cattuto','Efron':'Efron','Owen':'Owen','Silverman':'Silverman',
}

def main():
    rows=json.loads((DIR/'verified_references.json').read_text())
    (ROOT/'latex/references.bib').write_text('\n\n'.join(r['bibtex'] for r in rows)+'\n')
    src=ROOT/'manuscript/source'
    a=json.loads((BASE/'sections.json').read_text());si=json.loads((BASE/'si_sections.json').read_text())
    d=Document(BASE/'frontmatter.docx')
    d.paragraphs[10].text=(
      '专家研判、需求预测和公共决策中的集体判断，往往形成于先后发生、成员相互重叠的局部交流。经典从众实验区分了接受群体压力与借助他人信息的影响来源（Asch，1956；Deutsch 和 Gerard，1955）。一个判断得到另一人的回应，与它在同一小组中获得多人的共同支持，可能产生不同的影响。社会影响既曾压缩意见差异而损害群体准确性（Lorenz 等，2011），也能通过小组讨论和网络适应改善信息汇总（Navajas 等，2018；Becker 等，2017；Almaatouq 等，2020）。多人互动如何让某些意见取得影响，这种影响又在何时使群体判断更准确？')
    d.paragraphs[11].text=(
      '群体智慧研究关心判断汇总为何能够接近真值，以及这种优势如何随成员偏差和依赖关系变化（Galton，1907；Davis-Stober 等，2014；Larrick 和 Soll，2006）。互补知识也能提高群体解题表现（Hong 和 Page，2004），本文聚焦具有客观答案的数值判断，以集体估计的真值风险及其相对基线的改善衡量智慧。网络学习把聚合质量联系到影响权重（Golub 和 Jackson，2010）；连续从众研究则强调，人们可能偏好意见空间中较密集、较流行的位置（Heinrich Mora 等，2025；Denton 等，2026）。初始分布会改变社会影响的准确性后果（Almaatouq 等，2022）。局部密度既受人数影响，也受意见集中程度影响，因此需要追踪实际被放大的意见是否准确。')
    d.paragraphs[12].text=(
      '连续观点模型已从加权平均和有界信任等规则解释意见趋同与分化（DeGroot，1974；Hegselmann 和 Krause，2002）。高阶网络进一步把多人共同发生的互动表示为基本单元（Battiston 等，2020，2021；Majhi 等，2022）。单纯复形社会传染、高阶非线性共识和时序超图研究展示了联合互动对群体动力学的作用（Iacopini 等，2019；Neuhäuser 等，2020，2021），高阶有界信任及多数规则刻画了距离约束和群体状态竞争（Hickok 等，2022；Schawe 和 Hernández，2022；Noonan 和 Lambiotte，2021）。连续从众还需要解释日常观察形成的流行性与当场成员的支持如何共同决定概率参照，以及这种选择怎样累积为集体偏移和准确性变化。')
    a[4]['text']+=' 多节点结构中的团、模体与共同事件可分别刻画组织形式及动力学作用（Benson 等，2016；Battiston 等，2021）。'
    a[5]['text']=a[5]['text'].replace('候选意见的局部离散度为','这里将 k-dispersal 局部化为观察名单内的平均绝对距离（Heinrich Mora 等，2025；Denton 等，2026）；原距离和在固定 k 下与该平均仅相差常数，可由 β 吸收。候选意见的局部离散度为')
    a[7]['text']='经典文化传播中的频率从众强调对常见变体的偏好（Boyd 和 Richerson，1985；Henrich 和 Boyd，1998；Efferson 等，2008）。'+a[7]['text']
    a[9]['text']='时序网络将接触时点与拓扑分别表示（Holme 和 Saramäki，2012）。本文采用独立指数等待时间组织局部事件，其叠加和标记抽样遵循连续时间随机事件模拟的标准构造（Gillespie，1977）。'+a[9]['text']
    a[11]['text']='式（2）由每场参与人数与事件速率的乘积归一得到，用来统一方案间的预期参与预算。每单位时间有'
    a[18]['text']='本文用紧支撑的三角核 Kₕ(z)＝max(0,1−|z|/h) 表示支持随意见距离线性衰减、超过半径 h 后归零。这是同场支持的参数化选择。对参与集 G 中的候选者 r，定义得分及共同参照概率'
    a[21]['text']='多人支持的增强作用具有社会影响研究的概念基础（Latané，1981）。本文将其具体写入候选得分，并采用正权重指数归一化的概率选择形式（Luce，1959）；得分随同场成员及其状态变化。γ≥0 控制这种支持的强度。每场抽取一次共同参照 R，所有参与者基于同一份会前状态修订：'
    a[23]['text']+=' 凸组合更新与经典加权意见修订及部分妥协规则相衔接（Friedkin 和 Johnsen，1990；Deffuant 等，2000；Castellano 等，2009），共享参照及状态相关的同场得分则构成本文的高阶扩展。'
    a[42]['text']=(
      '本文以集体判断的准确性衡量群体智慧，群体判断取全体意见均值 m，客观真值为 θ，风险为 R(θ)＝E[(m(T)−θ)²]。经典聚合优势比较群体判断与随机成员的准确性（Davis-Stober 等，2014），本文研究互动带来的增量，以保持初始群体均值的 Mean 为基线。这一问题与社会影响及网络学习中的集体估计准确性相衔接（Lorenz 等，2011；Becker 等，2017；Golub 和 Jackson，2010）。平均个体平方误差等于群体均值平方误差加节点意见方差；跨任务均值方差则衡量集体判断的稳定性。准确共识另用真值误差与意见分散的联合阈值测量。')
    a[56]['text']=a[56]['text'].replace('ER-CC 按 p＝7/(N−1) 独立生成无向 ER 图','ER-CC 采用独立连边的 G(N,p) 随机图（Gilbert，1959），取 p＝7/(N−1)')
    a[57]['text']+=' 局部骨架与远程联系结合的思路来自小世界建模（Newman 和 Watts，1999）；完美匹配和指定面用于本研究的均匀暴露控制，具体的边度 7、面度 3 是比较设计。'
    a[58]['text']=a[58]['text'].replace('均取二维骨架。','均取二维骨架。其基础分别为小世界重连、随机块和优先连接机制（Watts 和 Strogatz，1998；Holland 等，1983；Barabási 和 Albert，1999）；补边与填面按本研究的比较目标设置。')
    a[58]['text']+=' 可穿戴接近传感器记录局部接触的技术基础见 Cattuto 等（2010）；同时接触三元组在此表示高阶事件机会。'
    a[66]['text']=a[66]['text'].replace('主带宽为 0.025。','主带宽为 0.025，核密度与边界处理遵循非参数密度估计方法（Silverman，1986）。')
    a[70]['text']+=' 重采样以非参数 bootstrap 为基础（Efron，1979），群体与轮次交叉重采样借鉴行列分别重采样的构造（Owen，2007）。'
    a[82]['text']=a[82]['text'].replace('信息结构实验固定 θ＝0.5，','信息结构实验固定 θ＝0.5，')
    a[82]['text']+=' 知情身份指初值围绕真值生成；偏差者围绕带共同偏差的中心生成，代码标签沿用 uninformed。两类截断高斯、人数比例及噪声比是用于分离信号准确性和意见紧密度的受控实验条件。'
    a[125]['text']+=' 复合传染研究也强调多源强化及其网络条件（Centola 和 Macy，2007；Centola，2010），本文将当场支持作用于连续意见的概率参照，再以共同修订追踪其集体影响。'
    a[127]['text']+=' 人类实验还揭示了对社会信息的异质响应及抗拒（Moussaïd 等，2013；Madirolas 和 de Polavieja，2015；Jayles 等，2017）；党派判断实验也显示社会学习可以改善估计（Becker 等，2019）。这些结果与本文的准确性条件相呼应：社会影响的方向及强度，需要结合被传播的判断来评价。'
    a[128]['text']+=' 群体决策理论同样表明，规模优势依赖信息环境（Kao 和 Couzin，2014），因而结构与规模检验应同时保留信息条件。'
    a[130]['text']+=' 规范改变实验中的临界少数比例针对集体约定的转换定义（Centola 等，2018），本文的边界则以估计风险过零定位。时钟还可扩展为非指数等待时间，结合非马尔可夫事件算法研究时间异质性（Masuda 和 Rocha，2018）。'
    # Clarify the generated biased population without changing code labels, data,
    # numerical results or any figure. In this model it is not an indifferent agent.
    replacements={'无信息者':'偏差者','无信息成员':'偏差群体成员','无信息群体':'偏差群体','σ无信息':'σ偏差'}
    for blocks in [a,si]:
        for b in blocks:
            for field in ['text','caption']:
                if field in b:
                    for old,new in replacements.items():b[field]=b[field].replace(old,new)
    (src/'sections.json').write_text(json.dumps(a,ensure_ascii=False,indent=2)+'\n')
    (src/'si_sections.json').write_text(json.dumps(si,ensure_ascii=False,indent=2)+'\n')
    for p in list(d.paragraphs)[16:]:p._element.getparent().remove(p._element)
    # The full bibliography is controlled by references.bib; frontmatter retains
    # a readable list for reviewing the source document independently.
    for r in sorted(rows,key=lambda v:v['key'].lower()):
        d.add_paragraph(f"{r['key']}. {r['title']} ({r['year']})."+(f" https://doi.org/{r['doi']}" if r['doi'] else f" {r['source_url']}"))
    d.save(src/'frontmatter.docx')
    (DIR/'citation_map.json').write_text(json.dumps(AUTHORS,ensure_ascii=False,indent=2)+'\n')
    print('Literature and model provenance integrated:',len(rows),'references.')

if __name__=='__main__':main()
