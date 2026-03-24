# 测试携带式技能演化框架

这个仓库是一个紧凑的实验框架，用来研究“技能级别的自主改进”以及“带测试补丁的演化”。

核心循环如下：

`failure -> proposal -> test-carrying patch -> skill-local CI -> global validation -> frontier update`

也就是：

`失败样例 -> 生成修复提案 -> 生成带测试的补丁 -> 技能级 CI -> 全局验证 -> 更新候选前沿`

## 项目做什么

这个项目不是 Web 服务，而是一个 Python 命令行实验框架。它会在小型 benchmark 上运行可编辑技能，自动发现失败样例，并尝试通过补丁和局部测试把技能逐步修复。

当前实现包括：

- 两个结构化迷你 benchmark
  - `officeqa_mini`
  - `sealqa_mini`
- 四个可编辑技能
  - `numeric_extraction`
  - `economic_timeseries_analysis`
  - `search_persistence`
  - `source_verification`
- 两种 proposer / builder 模式
  - 规则模式
  - LLM 模式，带自动回退
- 技能本地 CI
  - MRE
  - property
  - regression
- 消融实验、多次重复运行、结果聚合与表格导出

## 目录结构

```text
app/            CLI 入口与配置加载
configs/        OfficeQA、SealQA 以及消融实验配置
core/           类型定义、状态和 frontier 辅助逻辑
evolution/      执行器、提案器、补丁构建、CI、准入、主循环
llm/            LLM 客户端抽象、Schema、提示词模板
ci/             MRE / property / regression 执行器
skills/         可编辑技能及其本地测试资源
benchmarks/     officeqa_mini 和 sealqa_mini 数据
experiments/    套件运行、分析、聚合、表格导出
outputs/        每次运行的日志和汇总结果
tests/          单元测试和 smoke tests
```

## Benchmarks

### `officeqa_mini`

一个小型 OfficeQA 风格的结构化 benchmark，覆盖：

- `numeric_extraction`
- `timeseries_analysis`

每条样本包含：

- `question`
- `context`
- `answer`
- `task_type`
- `metadata`

### `sealqa_mini`

一个小型 SealQA 风格的检索 benchmark，覆盖：

- `search_persistence`
- `source_verification`

每条样本包含：

- `question`
- `retrievals`
- `answer`
- `task_type`
- `metadata`

其中 `retrievals` 故意混入了噪声、冲突和低可靠来源，用于制造需要“继续搜索”或“重新验证来源”的失败场景。

## Skills

### `numeric_extraction`

- 从紧凑的经济文本中提取特定字段的数值
- 对齐字段、时期和预期单位

### `economic_timeseries_analysis`

- 计算增长率和通胀调整后的结果
- 返回最终答案以及结构化中间状态

### `search_persistence`

- 判断当前能否下结论，还是应该继续搜索
- 跟踪证据数量、查询扩展和继续检索行为

### `source_verification`

- 为答案验证选择来源
- 优先使用高可靠来源，并处理冲突与交叉佐证逻辑

每个技能目录通常包含：

- `SKILL.md`
- `scripts/skill.py`
- `tests/mre_cases.jsonl`
- `tests/property_specs.yaml`
- `tests/regression_bucket.jsonl`
- `ci.yaml`

## 配置系统

实验从 `configs/*.yaml` 启动。这些文件实际上是“兼容 JSON 的 YAML”，因此：

- 如果环境安装了 `pyyaml`，会用 `yaml.safe_load`
- 如果没有安装 `pyyaml`，会自动回退到标准库 `json.loads`

配置项主要包括：

- benchmark 名称和数据切分
- 最大迭代次数和 frontier 大小
- 失败阈值与全局最小增益
- MRE / property / regression 开关
- proposer / builder 是否启用 LLM
- 重复运行次数
- 输出目录
- LLM provider / model / temperature

内置配置分为两组：

- OfficeQA
  - `configs/officeqa_full.yaml`
  - `configs/officeqa_no_mre.yaml`
  - `configs/officeqa_no_property.yaml`
  - `configs/officeqa_no_regression.yaml`
  - `configs/officeqa_stronger_global.yaml`
- SealQA
  - `configs/sealqa_full.yaml`
  - `configs/sealqa_no_mre.yaml`
  - `configs/sealqa_no_property.yaml`
  - `configs/sealqa_no_regression.yaml`
  - `configs/sealqa_stronger_global.yaml`

## 规则模式与 LLM 模式

`evolution/proposer.py` 和 `evolution/builder.py` 同时支持规则模式和 LLM 模式。

规则模式：

- 可复现
- 不依赖外部服务
- 适合作为第一次跑通项目的默认路径

LLM 模式：

- 使用 `llm/client.py`
- 提示词模板位于 `llm/prompts/`
- 期望模型输出严格结构化 JSON
- builder 生成的是补丁计划，而不是整份 Python 文件重写

如果没有设置 `LLM_API_KEY`，框架会自动退回 `MockLLMClient`，整个流程仍然可以跑通。

## 回退机制

如果 LLM 输出缺失、格式错误或 JSON 解析失败：

- proposer 会退回规则模式，并记录 `proposer_mode = "fallback_rule"`
- builder 会退回规则模式，并记录 `builder_mode = "fallback_rule"`

这个设计保证了即使没有外部模型接口，实验也能继续执行。

## 测试携带式补丁

builder 不只会改技能逻辑，也会同时更新该技能的本地测试资源。

例如对 `search_persistence` 的一次修复，可能会同时：

- 在 `SKILL.md` 中追加规则，说明证据不足时不能直接下结论
- 新增一个检索轮次不足的 MRE 用例
- 新增类似 `insufficient_evidence_blocks_conclusion` 的 property 检查
- 新增用于保证稳定行为的 regression 用例

对 `source_verification` 的修复，可能会：

- 加入“冲突时需要多源佐证”的规则
- 新增冲突来源场景的 MRE
- 新增可靠来源优先的 property 检查
- 新增稳定的 regression 用例

候选程序只有在通过启用的本地 CI 检查后，才有资格进入全局验证和准入流程。

## 如何运行

建议使用 Python 3 直接运行。

### 1. 进入项目目录

```bash
cd /home/wsy/Projects/wsy/skill_cli
```

### 2. 先跑测试

```bash
python3 -m unittest discover -s tests -v
```

### 3. 运行一次 OfficeQA 实验

```bash
python3 -m app.main --config configs/officeqa_full.yaml --run-id run_dev
```

### 4. 运行一次 SealQA 实验

```bash
python3 -m app.main --config configs/sealqa_full.yaml --run-id run_dev
```

### 5. 运行重复实验套件

```bash
python3 -m app.main --suite --config configs/officeqa_full.yaml
python3 -m app.main --suite --config configs/sealqa_full.yaml
```

### 6. 直接运行 suite 模块

```bash
python3 -m experiments.run_suite --config configs/sealqa_full.yaml
```

### 7. 分析单次运行结果

```bash
python3 -m experiments.analyze_results --run-root outputs/sealqa_mini/full/runs/run_001
```

### 8. 聚合重复运行结果

```bash
python3 -m experiments.aggregate_runs --config configs/officeqa_full.yaml
python3 -m experiments.aggregate_runs --config configs/sealqa_full.yaml
```

## 导出表格

导出单个 benchmark 的主表：

```bash
python3 -m experiments.export_tables \
  --output-root outputs/officeqa_mini/aggregated \
  --summary "Full=outputs/officeqa_mini/full/aggregated/aggregate_summary.json" \
  --summary "w/o MRE=outputs/officeqa_mini/no_mre/aggregated/aggregate_summary.json" \
  --summary "w/o Property=outputs/officeqa_mini/no_property/aggregated/aggregate_summary.json" \
  --summary "w/o Regression=outputs/officeqa_mini/no_regression/aggregated/aggregate_summary.json" \
  --summary "Stronger Global=outputs/officeqa_mini/stronger_global/aggregated/aggregate_summary.json"
```

同时导出两个 benchmark 的表以及组合表：

```bash
python3 -m experiments.export_tables \
  --combined-summary "officeqa_mini:Full=outputs/officeqa_mini/full/aggregated/aggregate_summary.json" \
  --combined-summary "officeqa_mini:w/o MRE=outputs/officeqa_mini/no_mre/aggregated/aggregate_summary.json" \
  --combined-summary "sealqa_mini:Full=outputs/sealqa_mini/full/aggregated/aggregate_summary.json" \
  --combined-summary "sealqa_mini:w/o MRE=outputs/sealqa_mini/no_mre/aggregated/aggregate_summary.json"
```

生成结果包括：

- `outputs/officeqa_mini/aggregated/main_table.md`
- `outputs/sealqa_mini/aggregated/main_table.md`
- `outputs/combined/combined_main_table.md`

## 消融实验

主要消融由以下配置项控制：

- `enable_mre`
- `enable_property`
- `enable_regression`

全局验证强度也可以通过以下配置增强：

- `global_validation_mode: stronger`
- `global_validation_repeats: N`

## 重复运行与输出目录

每次单独运行会保存到：

`outputs/<benchmark>/<experiment>/runs/<run_id>/`

其中常见产物包括：

- 每轮迭代的 JSON 记录
- `summary.json`
- `scores.csv`
- 本次运行复制出的 `workspace/`

重复运行的聚合结果会写到：

`outputs/<benchmark>/<experiment>/aggregated/aggregate_summary.json`

需要注意的是：每次运行时，框架都会把 `skills/` 和 `benchmarks/` 复制到当前 run 的工作目录里，再在副本上执行实验，因此不会直接污染仓库根目录下的技能文件。

## LLM 接入说明

如果你想使用真实模型，而不是默认 mock / fallback 路径，需要：

1. 在配置里把 `use_llm_proposer` 和 `use_llm_builder` 打开
2. 设置环境变量 `LLM_API_KEY`
3. 视 provider 情况设置 `LLM_BASE_URL`
4. 设置 `LLM_MODEL`

当前 `llm/client.py` 使用的是 OpenAI-compatible `chat/completions` 接口风格。

## 当前局限

- 目前只支持修改已有技能，不支持自动创建全新技能
- benchmark 规模仍然较小，属于 mini 版本
- 检索打分逻辑做了简化，但内部是自洽的
- LLM 补丁生成仍然受限于结构化 patch plan
- 执行过程仍然是确定性的 skill dispatch，而不是更通用的 agent
- SealQA 支持是刻意保持简化的，当前更像一个扩展点

## 后续扩展方向

如果要把当前 mock 或简化的 LLM 路径替换成真实模型后端，建议按这个方向扩展：

1. 在 `llm/client.py` 里实现具体 provider 的 HTTP 调用层
2. 保证输出继续满足 `llm/schemas.py`
3. 继续细化 `llm/prompts/` 下的提示词模板
4. 保留 `evolution/builder.py` 中的确定性本地写入逻辑
5. 保留 fallback 机制，保证实验可复现

另外，`executor / proposer / builder / CI` 这几个模块之间的分层，也是后续接入更大规模 SealQA 数据集或更通用搜索 agent 的主要扩展点。
