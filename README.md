# AGENT-dev

智能体比赛项目协作仓库。

## 当前状态

仓库已完成初始化，用于团队共同开发智能体比赛项目。后续可以在这里补充代码、文档、测试和比赛材料。

## 建议目录

- `docs/`：比赛规则、需求分析、方案设计、会议记录
- `src/`：智能体核心代码
- `tests/`：测试代码
- `scripts/`：运行、评估、数据处理脚本
- `data/`：数据文件（不要提交隐私数据或过大的文件）

## 邀请队员

仓库拥有者可以这样邀请队员：

1. 打开仓库的 **Settings → Collaborators**，或直接访问：
   <https://github.com/w1e2s65/AGENT-dev/settings/access>
2. 点击 **Add people**。
3. 输入队员的 GitHub 用户名或邮箱。
4. 发送邀请后，队员接受邀请即可共同提交代码。

## 队员开始开发

```bash
git clone https://github.com/w1e2s65/AGENT-dev.git
cd AGENT-dev
git checkout -b feature/你的功能名
# 修改代码后
git add .
git commit -m "说明你的修改"
git push origin feature/你的功能名
```

然后在 GitHub 上创建 Pull Request，由队友检查后合并。

## 协作约定

- 不要提交 API Key、账号密码、Token 等敏感信息。
- 不要直接提交大型数据集或大文件；必要时使用 Git LFS 或外部下载链接。
- 比赛规则、分工和截止时间建议放在 `docs/` 中。
- 重要修改尽量通过 Pull Request 合并，方便队友评审。
