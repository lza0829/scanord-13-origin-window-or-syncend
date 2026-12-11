# 场序 scanord

扫描线时序控制器（行/场同步 · 消隐 · 有效像素窗）。

合取：波形仿真过 ∧ 中途清场 ∧ 肩宽装载 ∧ 综合无锁存 ∧ 双册对读 ∧ 并跑区分 ∧ 坐标对拍 ∧ 坐标原点两听。

```sh
docker compose up -d --build
# 观测 http://127.0.0.1:9700
# API   http://127.0.0.1:14700/api/health
```

体量：多模块 RTL、6 套激励、24 夹具、30 策略空桩、13 页中文观测（右侧索引杂志栏，非双槽换皮）。

## 坐标原点：贴窗起算 / 贴同步尾起算

同一拍像素坐标只认一个原点，两种合法口径互斥：

| 锚点 | 贴窗起算（`coord_origin_porch`） | 贴同步尾起算（`coord_origin_sync`） |
| --- | --- | --- |
| 有效窗第一拍 | `(0, 0)` | 后移为 `(h_back, v_back)` |
| 同步尾沿的后肩样点 | 非零 `(h_back, v_back)` | `(0, 0)` |

- 窗外驱零按选定原点统一贯彻：可读区固定为「后肩角域 ∪ 有效窗」，
  区外横纵一齐归零，不做半套窗口起点、半套同步尾沿。
- 宽后肩（`wide_porch`）与更宽后肩（`origin_wider_porch`）样本在切到对面口径后
  样点表整表对调；更窄后肩（`origin_narrow_porch`）同样走这条口径。
- 邻签左右两槽的原点样点记录各自成串，不得写成同一串。
- 口径持久化在 `data/runs/origin.state`，冷启动后校尺 / 窗格 / 总页仍认同一原点。

```sh
sh scripts/run_origin.sh        # RTL 两核对拍 + 账本验收
python3 -m harness.origin_policy set sync   # 切换口径（写盘）
python3 -m harness.origin_policy --accept   # 完整验收（结束恢复缺省贴窗）
```
