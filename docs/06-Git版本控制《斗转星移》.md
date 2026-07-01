# Git 版本控制手册

> Git 日常命令速查 + GitLab 管理 + 基于时间节点切分支技巧。

---

## 一、初始化与配置

| 命令 | 说明 |
|------|------|
| `git init` | 初始化 Git 仓库 |
| `git clone <url>` | 克隆远程仓库 |
| `git config --global user.name "..."` | 设置用户名 |
| `git config --global user.email "..."` | 设置邮箱 |

---

## 二、日常工作流

| 命令 | 说明 |
|------|------|
| `git status` | 查看工作区状态 |
| `git add <file>` | 添加文件到暂存区 |
| `git add .` | 添加所有修改 |
| `git commit -m "message"` | 提交 |
| `git commit --amend` | 修改最近一次提交 |
| `git diff` | 工作区 vs 暂存区差异 |
| `git diff --staged` | 暂存区 vs 上次提交差异 |
| `git stash` | 暂存未提交修改 |
| `git stash pop` | 恢复最近 stash |

---

## 三、分支管理

| 命令 | 说明 |
|------|------|
| `git branch` | 列出本地分支 |
| `git branch <name>` | 创建分支 |
| `git checkout <branch>` | 切换分支 |
| `git checkout -b <branch>` | 创建并切换 |
| `git merge <branch>` | 合并分支 |
| `git rebase <branch>` | 变基（线性历史） |
| `git branch -d <branch>` | 删除已合并分支 |
| `git branch -D <branch>` | 强制删除分支 |

---

## 四、远程操作

| 命令 | 说明 |
|------|------|
| `git remote -v` | 查看远程仓库 |
| `git remote add origin <url>` | 添加远程 |
| `git fetch` | 拉取不合并 |
| `git pull` | 拉取并合并 |
| `git pull --rebase` | 拉取 + rebase |
| `git push origin <branch>` | 推送 |
| `git push -u origin <branch>` | 推送并设上游 |
| `git push --force-with-lease` | 安全强推 |

---

## 五、历史查看

| 命令 | 说明 |
|------|------|
| `git log` | 完整提交历史 |
| `git log --oneline --graph` | 图形化历史 |
| `git show <commit>` | 查看某次提交详情 |
| `git blame <file>` | 查看每行最后修改者 |

---

## 六、撤销与回退

| 命令 | 说明 |
|------|------|
| `git restore <file>` | 撤销工作区修改 |
| `git restore --staged <file>` | 取消暂存 |
| `git revert <commit>` | 安全撤销（保留历史） |
| `git reset --soft HEAD~1` | 撤销提交，保留暂存 |
| `git reset --hard HEAD~1` | 彻底撤销（谨慎） |
| `git cherry-pick <commit>` | 移植提交 |

---

## 七、标签

| 命令 | 说明 |
|------|------|
| `git tag` | 列出标签 |
| `git tag v1.0.0` | 轻量标签 |
| `git tag -a v1.0.0 -m "..."` | 附注标签 |
| `git push origin --tags` | 推送所有标签 |

---

## 八、基于时间节点切分支

```bash
cd /path/to/project
git fetch origin
git checkout dev1.0.0
git pull origin dev1.0.0

# 查看指定日期前的提交
git log --before="2026-01-20 00:00:00" --oneline -5

# 基于指定日期最新提交创建新分支
git checkout -b dev1.0.3 $(git log --before="2026-01-20 00:00:00" -1 --pretty=format:"%H")

# 验证
git log -1 --pretty=format:"%h %ad %s" --date=short

# 推送
git push origin dev1.0.3
```

---

## 九、GitLab 常用管理命令

| 命令 | 说明 |
|------|------|
| `sudo gitlab-ctl reconfigure` | 应用配置并启动 |
| `sudo gitlab-ctl start` | 启动 |
| `sudo gitlab-ctl stop` | 停止 |
| `sudo gitlab-ctl restart` | 重启 |
| `sudo gitlab-ctl status` | 状态 |
| `sudo gitlab-ctl tail` | 日志 |
| `gitlab-rake gitlab:check SANITIZE=true --trace` | 自检 |

### 修改 Nginx 端口
```bash
vim /etc/gitlab/gitlab.rb
# nginx['listen_port'] = 8000
gitlab-ctl reconfigure
gitlab-ctl restart
```

### 修改项目地址
```bash
vim /opt/gitlab/embedded/service/gitlab-rails/config/gitlab.yml
# host: 实际IP（原为localhost）
# port: 实际端口
```
