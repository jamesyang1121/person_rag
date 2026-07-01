# Java 开发运维手册

> JDK 安装部署、JVM 调优、Tomcat 配置、Maven 操作、Fastjson 速查。

---

## 一、JDK 安装（CentOS 7）

### 卸载自带的 OpenJDK
```bash
rpm -qa | grep openjdk
yum -y remove java-1.8.0-openjdk-headless-1.8.0.102-4.b14.el7.x86_64
yum -y remove java-1.7.0-openjdk-headless-1.7.0.111-2.6.7.8.el7.x86_64
java -version   # 验证
```

### 安装 Oracle JDK 8
```bash
tar -zxvf jdk-8u162-linux-x64.tar.gz
mv jdk1.8.0_162 /usr/local/
```

### 配置环境变量（/etc/profile）
```bash
export JAVA_HOME=/usr/local/jdk1.8.0_162
export JAVA_BIN=/usr/local/jdk1.8.0_162/bin
export PATH=$PATH:$JAVA_HOME/bin
export CLASSPATH=.:$JAVA_HOME/lib/dt.jar:$JAVA_HOME/lib/tools.jar
export JAVA_HOME JAVA_BIN PATH CLASSPATH
```

```bash
source /etc/profile
java -version    # 验证
```

---

## 二、JVM 参数调优

### Spring Boot JAR 启动
```bash
java -jar -server \
  -Xms256m -Xmx512m \
  -XX:CompressedClassSpaceSize=128m \
  -XX:MetaspaceSize=200m \
  -XX:MaxMetaspaceSize=200m \
  application.jar
```

### JVM 参数速查
| 参数 | 说明 | 示例 |
|------|------|------|
| `-Xms` | 初始堆内存 | `-Xms512m` |
| `-Xmx` | 最大堆内存 | `-Xmx1024m` |
| `-XX:PermSize` | 永久代初始大小（JDK7） | `-XX:PermSize=128m` |
| `-XX:MaxPermSize` | 永久代最大值（JDK7） | `-XX:MaxPermSize=256m` |
| `-XX:MetaspaceSize` | 元空间初始大小（JDK8+） | `-XX:MetaspaceSize=200m` |
| `-XX:MaxMetaspaceSize` | 元空间最大值（JDK8+） | `-XX:MaxMetaspaceSize=200m` |
| `-XX:CompressedClassSpaceSize` | 压缩类空间 | `-XX:CompressedClassSpaceSize=128m` |
| `-server` | 服务端模式 | - |

### 常用 JVM 配置组合

| 场景 | 配置 |
|------|------|
| 轻量应用 | `-Xms512m -Xmx512m` |
| 中型应用 | `-Xms1024m -Xmx1024m -XX:PermSize=128m -XX:MaxPermSize=256m` |
| 大型应用 | `-Xms4096m -Xmx4096m -XX:PermSize=512M -XX:MaxPermSize=1024m` |

---

## 三、Tomcat 配置

### Windows 配置 JVM
在 `bin/catalina.bat` 第一行加入：
```bat
set JAVA_OPTS=-Xms512m -Xmx512m
```

在 `bin/startup.bat` 中 `if "%OS%" == "Windows_NT" setlocal` 下一行：
```bat
SET JAVA_HOME=D:\JDK1.8
```

### Linux 配置 JVM
在 `bin/catalina.sh` 中 `cygwin=false` 前加入：
```bash
export JAVA_OPTS="-Xms512m -Xmx1024m -XX:PermSize=128m -XX:MaxPermSize=256m"
```

### Connector 调优
```xml
<Connector port="8080" protocol="HTTP/1.1"
    connectionTimeout="20000"
    redirectPort="8443"
    maxHttpHeaderSize="65536"
    maxPostSize="4194304"
    URIEncoding="UTF-8"/>
```

> 当遇到 `Request header is too large` 错误时，加大 `maxHttpHeaderSize`。

### 虚拟目录配置
在 `server.xml` 的 `<Host>` 节点内添加：
```xml
<Context path="/app" reloadable="true" docBase="E:\JavaWorkSpace\app\WebRoot" />
```

---

## 四、Maven 常用操作

### Maven 打包
```bash
# 跳过测试
mvn clean package -Dmaven.test.skip=true -Pdev
```

### 本地 JAR 导入 Maven 仓库
```bash
# Oracle JDBC 驱动
mvn install:install-file \
  -DgroupId=com.oracle \
  -DartifactId=ojdbc6 \
  -Dversion=11.2.0.4 \
  -Dpackaging=jar \
  -Dfile=D:\Apache\local_jar\ojdbc6.jar

# SQL Server JDBC 驱动
mvn install:install-file \
  -DgroupId=com.microsoft.sqlserver \
  -DartifactId=sqljdbc \
  -Dversion=4.0 \
  -Dpackaging=jar \
  -Dfile=D:\Apache\local_jar\sqljdbc4.jar

# 第三方 API JAR
mvn install:install-file \
  -DgroupId=com.dahantc.api \
  -DartifactId=dahantc-http-json-api \
  -Dversion=1.0 \
  -Dpackaging=jar \
  -Dfile=D:\Apache\local_jar\dahantc-http-json-api.jar
```

---

## 五、Fastjson API 速查

### Maven 依赖
```xml
<dependency>
    <groupId>com.alibaba</groupId>
    <artifactId>fastjson</artifactId>
    <version>1.2.47</version>
</dependency>
```

### 核心静态方法（com.alibaba.fastjson.JSON）

| 方法 | 说明 |
|------|------|
| `parse(String text)` | JSON文本 → JSONObject/JSONArray |
| `parseObject(String text)` | JSON文本 → JSONObject |
| `parseObject(String text, Class<T> clazz)` | JSON文本 → JavaBean |
| `parseArray(String text)` | JSON文本 → JSONArray |
| `parseArray(String text, Class<T> clazz)` | JSON文本 → List\<T\> |
| `toJSONString(Object object)` | JavaBean → JSON文本 |
| `toJSONString(Object object, boolean prettyFormat)` | JavaBean → 格式化JSON |
| `toJSON(Object javaObject)` | JavaBean → JSONObject/JSONArray |

### SerializerFeature 常用配置

| 参数 | 说明 |
|------|------|
| `QuoteFieldNames` | key 是否用双引号（默认 true） |
| `WriteMapNullValue` | 输出值为 null 的字段 |
| `WriteNullListAsEmpty` | null List → [] |
| `WriteNullStringAsEmpty` | null String → "" |
| `WriteNullNumberAsZero` | null Number → 0 |
| `WriteNullBooleanAsFalse` | null Boolean → false |
| `PrettyFormat` | 格式化输出 |
| `WriteDateUseDateFormat` | 使用全局日期格式（yyyy-MM-dd） |
| `WriteClassName` | 写入类型信息（反序列化用） |
| `SortField` | 按字段名排序输出 |
| `DisableCircularReferenceDetect` | 消除循环引用 |
| `SkipTransientField` | 跳过 transient 字段 |

### 类库对应关系
- `JSONArray` ≈ `List<Object>`
- `JSONObject` ≈ `Map<String, Object>`

- JSON 反序列化没有真正的数组，本质类型都是 `List<Object>`

---

## 六、Spring Boot JAR 启动脚本

```bash
#!/bin/bash
cur=saassys.jar
mv /opt/app/service-0.0.1-SNAPSHOT.jar /opt/app/$cur

# 停旧进程
pid=$(ps -ef | grep $cur | grep -v grep | awk '{ print $2 }')
echo $pid
kill -9 $pid
sleep 1

# 启动
nohup /usr/java/jdk1.8.0_162/bin/java \
  -Xms256m -Xmx512m \
  -XX:CompressedClassSpaceSize=128m \
  -XX:MetaspaceSize=200m \
  -XX:MaxMetaspaceSize=200m \
  -jar /opt/app/$cur \
  >> /opt/app/app.log 2>&1 &

sleep 1
pid=$(ps -ef | grep $cur | grep -v grep | awk '{ print $2 }')
if [[ $pid = 0 ]]; then
    echo "$cur 启动失败"
else
    echo "$cur 启动成功 PID:$pid"
fi
```
