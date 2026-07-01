# Linux 系统运维手册

> 涵盖 CentOS 7 / Ubuntu / TencentOS 系统管理与日常运维核心操作。

---

## 一、系统日志管理（journalctl）

### 临时清理
```bash
# 按大小限制清理
sudo journalctl --vacuum-size=100M

# 按时间范围清理（保留最近 N 天）
sudo journalctl --vacuum-time=7d
```

### 永久策略配置
编辑 `/etc/systemd/journald.conf`：
```ini
[Journal]
SystemMaxUse=100M
SystemMaxFileSize=50M
MaxRetentionSec=1week
Storage=persistent
```
```bash
sudo systemctl restart systemd-journald
```

### 日志实时查看
```bash
tail -f /var/log/messages    # 系统日志
tail -f /var/log/secure      # SSH 登录日志
tail -f /var/log/cron        # 定时任务日志
```

---

## 二、YUM 源配置

### 阿里云源（CentOS 7）
```bash
# 备份
sudo mv /etc/yum.repos.d/CentOS-Base.repo /etc/yum.repos.d/CentOS-Base.repo.backup

# 下载
sudo curl -o /etc/yum.repos.d/CentOS-Base.repo http://mirrors.aliyun.com/repo/Centos-7.repo
sudo curl -o /etc/yum.repos.d/epel.repo http://mirrors.aliyun.com/repo/epel-7.repo

# 刷新缓存
sudo yum clean all
sudo yum makecache
```

### 腾讯云源
```bash
sudo curl -o /etc/yum.repos.d/CentOS-Base.repo https://mirrors.cloud.tencent.com/repo/centos7_base.repo
sudo yum clean all && sudo yum makecache
```

### 禁用问题仓库
```bash
sudo yum-config-manager --disable centos-sclo-rh
```

---

## 三、防火墙管理

```bash
systemctl stop firewalld      # 停止
systemctl disable firewalld   # 禁止开机启动
firewall-cmd --state          # 查看状态

# 放行服务/端口
firewall-cmd --permanent --add-service=http
firewall-cmd --permanent --add-service=https
firewall-cmd --permanent --add-port=8080/tcp
firewall-cmd --reload
firewall-cmd --list-all
```

### SELinux 管理

```bash
getenforce                # 查看当前模式
setenforce 0              # 临时关闭（Permissive）
setenforce 1              # 恢复强制（Enforcing）

# 永久关闭
sed -i 's/SELINUX=enforcing/SELINUX=disabled/' /etc/selinux/config

# 为 Samba 共享目录设置上下文
chcon -t samba_share_t /share
semanage fcontext -a -t samba_share_t "/share(/.*)?"
restorecon -Rv /share

# semanage 不存在时安装
yum install policycoreutils-python -y
```

---

## 四、压缩解压

### tar 打包
```bash
tar -zcvf archive.tar.gz /path/dir     # 打包压缩
tar -zxvf archive.tar.gz -C /target    # 解压到指定目录
```

### zip 常用参数
| 参数 | 说明 |
|------|------|
| `-r` | 递归处理子目录 |
| `-m` | 压缩后删除源文件 |
| `-q` | 安静模式 |
| `-o` | 统一文件修改时间为压缩时间 |

### unzip 常用参数
| 参数 | 说明 |
|------|------|
| `-o` | 覆盖已有文件不询问 |
| `-d <目录>` | 解压到指定目录 |
| `-n` | 不覆盖已有文件 |
| `-l` | 查看压缩包内容（不解压） |
| `-t` | 检查压缩包完整性 |

---

## 五、Crontab 定时任务

```bash
systemctl start/stop/restart/reload crond
systemctl status crond
tail -f /var/log/cron    # 查看日志
```

### 常用 cron 表达式
```
30 21 * * * /etc/init.d/nginx restart          # 每晚21:30重启nginx
45 4 1,10,22 * * /etc/init.d/nginx restart     # 每月1/10/22日 4:45重启
0,30 18-23 * * * /etc/init.d/nginx restart     # 每日18-23点 每30分钟
* */1 * * * /etc/init.d/nginx restart          # 每小时
0 23 * * 6 /etc/init.d/nginx restart           # 每周六23:00
*/30 * * * * /usr/sbin/ntpdate 210.72.145.20   # 每半小时同步时间
```

### 环境变量问题
crontab 最常见的问题是环境变量缺失。在 shell 脚本开头加入：
```bash
#!/bin/sh
. /etc/profile
. ~/.bash_profile
```

---

## 六、Swap 虚拟内存

### 大小建议
| 物理内存 | Swap 大小 |
|----------|-----------|
| ≤4G | 内存 × 2 |
| 4-8G | 等于内存 |
| 8-64G | 8G |
| 64-256G | 16G |

### 创建 Swap
```bash
# 8G = 8388608, 16G = 16777216
dd if=/dev/zero of=/var/swapdata bs=1024 count=16777216
mkswap /var/swapdata
chmod -R 0600 /var/swapdata
swapon /var/swapdata

# 开机自动挂载
echo '/var/swapdata swap swap defaults 0 0' >> /etc/fstab
```

### swappiness 调优
```bash
cat /proc/sys/vm/swappiness    # 查看
echo 'vm.swappiness=60' >> /etc/sysctl.conf  # 建议 60
```

### 删除 Swap
```bash
swapoff -v /var/swapdata
rm -rf /var/swapdata
# 删除 /etc/fstab 中对应行
```

---

## 七、磁盘管理

### 查看磁盘
```bash
lsblk                             # 查看分区和磁盘
df -h                             # 查看空间使用
fdisk -l                          # 分区信息
blkid                             # 查看硬盘 label
du -sh ./*                        # 统计各文件夹大小
du -h -x --max-depth=1            # 查看文件占磁盘空间
free -m                           # 内存占用
```

### CPU 信息
```bash
cat /proc/cpuinfo | grep "physical id" | sort | uniq | wc -l  # 物理CPU数
cat /proc/cpuinfo | grep "cores" | uniq                        # CPU核数
cat /proc/cpuinfo | grep "processor" | wc -l                   # 逻辑CPU数
```

### 进程资源
```bash
top -d 1 -p [PID]          # 查看进程内存占用
kill -9 [PID]              # 杀进程
```

### 端口检查
```bash
netstat -lnp | grep [端口]  # 经典方式
ss -tuln | grep [端口]      # 推荐（更快）
lsof -i :[端口]             # 查看端口被谁占用
```

### 查找大文件
```bash
find / -type f -size +100M -exec ls -lh {} \;
```

### 主机名配置
```bash
hostnamectl set-hostname new-hostname
```

### LVM 磁盘空间转移（/home → /）
```bash
# 1.备份
tar cvf /tmp/home.tar /home

# 2.卸载（若无法卸载，先终止占用进程：fuser -km /home）
umount /home

# 3.删除 home LV（CentOS: centos-home, TencentOS: ts-home）
lvremove /dev/mapper/centos-home

# 4.扩展 root LV
lvextend -L +700G /dev/mapper/centos-root

# 5.扩展文件系统
xfs_growfs /dev/mapper/centos-root

# 6.重建 home LV
lvcreate -L 100G -n /dev/mapper/centos-home
mkfs.xfs /dev/mapper/centos-home
mount /dev/mapper/centos-home

# 7.恢复数据
tar xvf /tmp/home.tar -C /home/
```

---

## 八、文件传输（SCP）

```bash
# 上传本地到远程
scp /path/filename username@servername:/path/
scp -P 53022 /var/builds/website.tar root@1.15.101.139:/www/wwwroot/

# 从远程下载
scp username@servername:/path/filename /local/path/

# 递归复制目录
scp -r username@servername:/remote/dir /local/dir
scp -r /local/dir username@servername:/remote/dir
```

---

## 九、主机与 Docker 文件互传

```bash
# 传文件进容器
docker cp /path/file 容器ID:/container/path

# 从容器传到主机
docker cp 容器ID:/container/path /host/path
```

---

## 十、SSH 配置

### CentOS 允许 root 远程登录
编辑 `/etc/ssh/sshd_config`：
```
PermitRootLogin yes
```
```bash
systemctl restart sshd
```

### Ubuntu 配置 SSH
```bash
sudo apt update
sudo apt install openssh-server
sudo systemctl start ssh
sudo systemctl enable ssh
# 编辑 /etc/ssh/sshd_config 设置 PermitRootLogin yes
sudo systemctl restart ssh
```

### SSH 登录
```bash
ssh -l root 192.168.1.100 -p 53022
```

---

## 十一、软件管理（RPM/YUM）

```bash
# 查找已安装
rpm -qa | grep -i mysql

# yum 卸载
yum remove xxx-mysql-xxx

# rpm 普通卸载
rpm -e xxx-mysql-xxx

# rpm 强制卸载（忽略依赖）
rpm -e --nodeps xxx-mysql-xxx
```

---

## 十二、开机/关机/重启

```bash
reboot                     # 普通重启
shutdown -r now            # 立刻重启
shutdown -r +10            # 10分钟后重启
shutdown -r 20:35          # 定时重启
shutdown -c                # 取消重启

halt                       # 立刻关机
poweroff                   # 立刻关机
shutdown -h now            # 立刻关机
shutdown -h +10            # 10分钟后关机
```

---

## 十三、vi/vim 基本操作

```bash
vim /path/file    # 打开文件
i                 # 进入编辑模式
Esc               # 退出编辑模式
:wq               # 保存并退出
```

### 文件格式问题（^M 错误）
```bash
vim test.sh
:set ff              # 查看格式（dos/unix）
:set fileformat=unix # 转为 Unix 格式
:wq
```

---

## 十四、cat / tee 重定向

```bash
# cat 覆盖写入（不解析变量）
cat > target_file << 'EOF'
content line 1
content line 2
EOF

# cat 追加写入
cat >> target_file << 'EOF'
appended content
EOF

# tee 覆盖写入（同时输出到终端）
tee target_file << 'EOF'
content
EOF

# tee 追加写入
tee -a target_file << 'EOF'
appended content
EOF
```

**区别：** `tee` 会同步输出到终端，方便校验；生产环境改系统文件优先用 `tee`。

---

## 十五、mysqlbinlog 解析

```bash
# 解析 binlog 输出到文件
mysqlbinlog --base64-output=DECODE-ROWS -vv /path/mysql-bin.001030 > output.sql

# 过滤指定表的 update 操作
mysqlbinlog --base64-output=DECODE-ROWS -v /path/mysql-bin.001031 \
  | grep -E -A 50 "Update_rows.*table_name" > result.sql
```

---

## 十六、USB 手机网络共享

```bash
ip addr show                # 查看是否识别（如 enp0s45u3）
dhclient enp0s18f2u3        # 获取 IP
ping www.baidu.com          # 验证
```

---

## 十七、Linux 网络配置

```bash
# 网络配置文件目录
/etc/sysconfig/network-scripts/

# 防火墙
systemctl stop firewalld
systemctl disable firewalld
```

---

## 十八、SVN 服务器搭建

```bash
yum install subversion
mkdir /usr/svn
svnadmin create /usr/svn   # 创建仓库

# 配置 /usr/svn/conf/passwd
[users]
james = xxxxx
guest = xxxxx

# 配置 /usr/svn/conf/authz
[/]
james = rw
guest = r
* =

# 配置 /usr/svn/conf/svnserve.conf（去掉5个注释）
anon-access = read
auth-access = write
password-db = passwd
authz-db = authz
realm = My SvnRep

# 启动
svnserve -d -r /usr/svn     # 默认端口 3690
```

---

## 十九、Ollama DeepSeek 配置

### 服务配置文件 `/etc/systemd/system/ollama.service`
```ini
[Service]
Environment="OLLAMA_HOST=0.0.0.0"
Environment="OLLAMA_ORIGINS=*"
Environment="OLLAMA_NUM_PARALLEL=10"
Environment="OLLAMA_MAX_LOADED_MODELS=4"
Environment="OLLAMA_NUM_THREADS=16"
Environment="OLLAMA_KEEP_ALIVE=24h"
```

```bash
sudo systemctl daemon-reload
sudo systemctl restart ollama
```

### GPU 指定
```bash
export CUDA_VISIBLE_DEVICES="0"    # 使用第一块 GPU
```

### 环境变量列表
| 变量 | 说明 | 默认值 |
|------|------|--------|
| OLLAMA_HOST | 服务地址 | 空 |
| OLLAMA_KEEP_ALIVE | 模型内存保持 | 5m |
| OLLAMA_MAX_LOADED_MODELS | 最大加载模型数 | 1 |
| OLLAMA_NUM_PARALLEL | 并行请求数 | 1 |
| OLLAMA_NUM_THREADS | 线程数 | - |
| OLLAMA_ORIGINS | CORS 允许来源 | 空 |

---

## 二十、输出重定向补充

- `>` 覆盖写入（清空原有文件）
- `>>` 追加写入（文件末尾添加）
- `2>&1` 将标准错误重定向到标准输出
- `2>/dev/null` 丢弃标准错误

---

## 二十一、Samba 共享（Windows 映射网络驱动器）

### 安装
```bash
yum install samba samba-client samba-common -y
# 若某仓库报错，临时禁用
yum --disablerepo=grafana install samba samba-client samba-common -y
```

### 创建共享目录和用户
```bash
mkdir -p /share
chmod 777 /share

# 创建 Samba 专用用户（必须是系统用户）
useradd smbuser
smbpasswd -a smbuser     # 设置 Samba 密码（与系统密码独立）
```

### 配置 /etc/samba/smb.conf
```ini
[global]
        workgroup = SAMBA
        security = user
        passdb backend = tdbsam

[share]
    path = /share
    browseable = yes
    writable = yes
    guest ok = no                 # 禁止匿名访问
    valid users = smbuser         # 只允许该用户
    create mask = 0777
    directory mask = 0777
```

### 启停与防火墙
```bash
systemctl start smb nmb
systemctl enable smb nmb
systemctl status smb nmb

# 防火墙放行
firewall-cmd --permanent --add-service=samba
firewall-cmd --reload
```

### SELinux 处理
```bash
setenforce 0                # 快速测试时临时关闭
# 或正确设置上下文
chcon -t samba_share_t /share
semanage fcontext -a -t samba_share_t "/share(/.*)?"
restorecon -Rv /share
```

### Windows 客户端连接
1. **清除旧凭据**（关键！）：控制面板 → 凭据管理器 → Windows 凭据 → 删除服务器 IP 相关条目
2. 映射网络驱动器：`\\192.168.1.100\share`
3. 输入凭据：用户名 `smbuser`，密码为 `smbpasswd` 设置的密码

### 排错速查
| 现象 | 检查 |
|------|------|
| 反复弹出密码框 | 清除 Windows 凭据缓存 |
| 访问被拒绝 | `setenforce 0` 测试；检查防火墙 |
| 无法找到网络路径 | 确认 IP 可 ping；确认 smb/nmb 运行 |
| 写入失败 | `chmod 777 /share`；确认 `writable = yes` |

```bash
tail -f /var/log/samba/log.smbd    # 查看 Samba 日志
```
