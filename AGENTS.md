# vertex2openai 项目协作与维护规范

## 新增 Vertex AI 模型必查规范（Location Checklist）

每次往 `vertexModels.json` 添加新模型前，**必须先按真实区域端点完成 Location 探测并核对后再提交**：

1. **严禁只测全局域名**：不能仅测 `https://aiplatform.googleapis.com/.../locations/{loc}/...`（全局域名会忽略 URL 路径里的 `location` 段并返回 HTTP 200，测不出真实机房可用性）。
2. **按 Vertex AI 三类真实域名全量扫描 `:countTokens`**（零推理费用、不撞 429）：
   - 全局：`https://aiplatform.googleapis.com/v1beta1/projects/{pid}/locations/global/publishers/google/models/{model}:countTokens`
   - 多区域（REP）：`https://aiplatform.{us|eu}.rep.googleapis.com/v1beta1/projects/{pid}/locations/{us|eu}/publishers/google/models/{model}:countTokens`（注意不是 `us-aiplatform.googleapis.com`）
   - 全部单区域：`https://{region}-aiplatform.googleapis.com/v1beta1/projects/{pid}/locations/{region}/publishers/google/models/{model}:countTokens`
   - 可直接运行：`python scripts/probe_model_locations.py <MODEL_NAME> <EXPRESS_KEY> <PROJECT_ID>`（加 `--verify-gen` 可顺带对 200 区域做极简 `:generateContent` 抽测）。
3. **推理端点二次抽测**：对 `:countTokens` 返回 `200` 的区域再抽测 1 次真实 `:generateContent`（`maxOutputTokens: 8`），确认不仅是 tokenizer 可用，推理端点也真正放行。
4. **同步记录结果**：将核对后的可用区域写入 `vertexModels.json` 的 `express_locations` 字段（分组级或 `model_capabilities` 单模型级），并同步记录到提交说明 / `CHANGES.md`。

## Express 区域路由实现约束

- 环境变量 `VERTEX_BASE_URL` 非空时，`resolve_express_base_url()` 必须返回 `None`，严禁覆盖用户自定义反代/网关地址。
- 仅当 Express Key 绑定了有效 `project_id` 并拼出完整 `projects/{pid}/locations/{loc}/...` 路径时，才切换区域 `base_url`；未绑定 `project_id` 退回裸模型名时必须保持 `base_url=None`。
- 钉定路径失败回退裸模型名时，`fallback_client_factory` 必须传 `base_url=None` 与 `priority_paygo=False`。
- Priority PayGo 请求头仅对 `/locations/global/` 注入，非 `global` 区域不加。
- 所有文本文件保持 UTF-8（无 BOM）+ 纯 LF（`\n`）换行符。
