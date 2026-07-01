# Jenkins 发布流水线手册

> 覆盖 VUE 前端、Spring Boot 后端、Docker 镜像三种常见发布流程。

---

## 一、VUE 前端项目发布

### Jenkins 构建步骤（Execute Shell）

```bash
cd /var/lib/jenkins/workspace/Test-operation-center   # 进入工作目录

# 可选：检查环境
node -v
npm -v

# 切换淘宝源
npm config set registry https://registry.npm.taobao.org
npm config get registry              # 验证

npm install                           # 安装依赖
npm run build                         # 打包

# 打包压缩（方便传输）
cd dist
rm -rf Test-operation-center.tar.gz
tar -zcvf Test-operation-center.tar.gz *
```

### 部署步骤（Send build artifacts over SSH）

```bash
cd /www/wwwroot/eoc.chem-cloud.com         # 目标目录
tar -zxvf Beta-operation-center.tar.gz -C dist   # 解压
rm -rf Beta-operation-center.tar.gz        # 清理

# Nginx 配置参考
# root /www/wwwroot/eoc.chem-cloud.com/dist;
# try_files $uri $uri/ /index.html;
```

### 常见错误
- **Status [127]**：目标服务器找不到 `sh` 或脚本文件。检查目标路径和脚本是否存在。

---

## 二、Docker 项目发布

### 完整流程（三步走）

#### 第一步：Jenkins 构建镜像
```bash
cd /var/lib/jenkins/workspace/Test-Ccbc-intershop-web
rm -rf website

docker build . -t xchemi_website                     # 构建镜像
docker save -o website.tar xchemi_website:latest     # 导出镜像文件
```

#### 第二步：Jenkins SSH 发送到目标服务器
```
Source files: website.tar
Remote directory: /www/wwwroot/192.168.0.105.8019
```

#### 第三步：目标服务器部署
需要在目标服务器先创建 volume：
```bash
docker volume create xchemi_static
docker volume inspect xchemi_static
# 默认路径：/var/lib/docker/volumes/xchemi_static/_data/
```

部署脚本（xxx.sh）：
```bash
cd /www/wwwroot/192.168.0.105.8019
docker load -i website.tar
docker rm -f xchemi_website
docker run \
  --restart=always \
  --name xchemi_website \
  -d -p 9019:3000 \
  -e NODE_ENV=development \
  -v xchemi_static:/app/src/static \
  xchemi_website:latest
```

### 流程对应关系
| 步骤 | 由 Jenkins 哪个环节完成 |
|------|------------------------|
| 1. 拉代码 | 源码管理 → Git |
| 2-4. 构建+导出 | Build Steps → Execute shell |
| 5-7. 传输+部署 | 构建后操作 → Send build artifacts over SSH |

---

## 三、Spring Boot JAR 项目发布

### Jenkins 构建步骤
```bash
# Maven 打包（跳过测试）
mvn clean package -Dmaven.test.skip=true -Pdev
```

### 部署脚本（SSH 到目标执行）
```bash
#!/bin/bash
cur=common-api.jar

# 移动构建产物
mv /var/lib/jenkins/workspace/Java-common-api/api/common-api/target/$cur /opt/molbase/erp/$cur

# 停旧进程
pid=$(ps -ef | grep $cur | grep -v grep | awk '{ print $2 }')
echo $pid
kill -9 $pid
sleep 1

# 启动
nohup /usr/local/jdk/bin/java \
  -Xms256m -Xmx512m \
  -XX:CompressedClassSpaceSize=128m \
  -XX:MetaspaceSize=200m \
  -XX:MaxMetaspaceSize=200m \
  -jar /opt/molbase/erp/$cur \
  >> /opt/molbase/erp/common-api.log 2>&1 &

sleep 1

# 验证
pid=$(ps -ef | grep $cur | grep -v grep | awk '{ print $2 }')
if [[ $pid = 0 ]]; then
    echo "$cur 启动失败"
else
    echo "$cur 启动成功 PID:$pid"
fi
```

---

## 四、常见问题总结

| 问题 | 原因 | 解决 |
|------|------|------|
| Status [127] | sh 文件找不到 | 检查目标路径和脚本文件 |
| 脚本报 ^M 错误 | Windows 换行符 | `:set fileformat=unix` 后 `:wq` |
| npm install 慢 | 国外源 | 切换淘宝源 |
| Docker volum 不存在 | 未创建 | `docker volume create xxx` |
