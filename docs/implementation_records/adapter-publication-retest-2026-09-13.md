# Adapter 联合发布事务定向整改（2026-09-13）

基于 A `8ff7b348544307b2acdd6b8fc80509086272034c` 的复验反馈，接续集成基线 `fdeae1a94529abf07e44680dca8d16eb250de727`。

## 整改

- IML CLI 将外层 PublicationClaim 显式传入 AdapterRunContext。Adapter 校验目录确在该 claim 覆盖内并复用精确 token，不再重复取得 Artifact claim，也不提交或释放借用的联合 claim。CLI 继续负责 Evidence/runtime/Artifact 的统一提交与失败回滚。
- 共享回滚在每个正式目标删除前重新检查全组 token；每次备份恢复与文件发布前重新检查所有权。Artifact 验证失败清理的检查下沉到实际删除辅助函数内，避免复用进入辅助函数前的旧检查结果。
- staging 发布遇到所有权错误时清理本事务独有的 staging；新 owner 的正式目录、claim 和旧备份保留，不尝试抢回所有权。

## 验证

- 借用三目标 claim 的成功、失败回滚及修正后重试测试均通过，模型合同 backend 确实调用一次且没有自冲突。
- IML 和 REVIEW 的晚期切换探针：在验证失败清理入口替换 token、放入 new-owner.txt，两者均返回 ARTIFACT_CLAIM_LOST 且文件/新 token 保留。
- 跨目标回滚切换与删除辅助函数入口切换探针均通过，旧备份保留。
- 全仓实跑：618 passed、1 xfailed（延期 P2）；后续仅补备份失败路径 staging 清理与测试 import 排序，Adapter 再跑 152 passed，全仓 Ruff 通过。

## 状态与边界

本轮是本地合同整改，不替代 A 独立复验，也不声明完成真实 IML 模型重跑或跨进程任意文件篡改防御。文件系统 token 协议不是面对不合作写入者的 OS 强锁。

B-VISION/B-REVIEW 保持 CHANGES_REQUESTED，待 A 对冻结提交重新复验；B-REVIEW 正式开发集、阈值和正常促销误报率仍未完成。INT-DEMO 保持已审核 DONE；不推进服务器或延期 P2。未创建 PR、未合并 main。
