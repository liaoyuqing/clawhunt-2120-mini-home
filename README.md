# mini-home-layout-admin

会员空间平台 · 小程序首页「入口格」与「轮播运营位」的数据模型与管理接口。
对应工单：【S3-MINI-018】首页入口格与轮播运营位：数据模型与管理接口。

## 1. 功能范围

| 交付物 | 位置 |
| --- | --- |
| ORM 模型（两张表） | `app/models.py` |
| Alembic 迁移（可升级可回滚） | `alembic/versions/0001_home_layout.py` |
| 管理接口 | `app/api/home.py` |
| 业务规则服务层 | `app/services/home_layout.py` |
| 页面白名单常量 | `app/paths.py` |
| 缓存失效实现 | `app/cache.py` |
| 默认入口格种子数据 | `seeds/default_entries.py` |
| 测试 | `tests/` |

数据表：`mini_home_entries`（入口格）、`mini_home_banners`（轮播）。
两表统一含 `id`(UUID)、`org_id`、`site_id`、`created_at`、`created_by`、
`updated_at`、`deleted_at`（软删除）。

## 2. 依赖与运行环境

* Python 3.11+
* PostgreSQL 16（需支持原生 ENUM、时区时间戳、`pg_advisory_xact_lock`）
* Redis 7.x（首页缓存）

安装：

```bash
pip install -r requirements.txt
```

## 3. 配置（只读环境变量，缺失即启动失败）

| 环境变量 | 说明 |
| --- | --- |
| `CLAWHUNT_DATABASE_URL` | PostgreSQL DSN，Alembic 与应用都用它 |
| `CLAWHUNT_REDIS_URL` | Redis DSN |
| `CLAWHUNT_TEST_DATABASE_URL` | 跑测试用的独立库（可与上面同库，但测试会清表） |

三个变量都没有默认值。`app/config.py:load_settings` 在任一变量缺失或为空串时
抛出 `ConfigError`，进程直接启动失败，不会带着猜测的默认值跑起来。

示例（把尖括号里的内容换成真实值）：

```bash
export CLAWHUNT_DATABASE_URL="postgresql+psycopg://<user>:<password>@<host>:<port>/<db>"
export CLAWHUNT_REDIS_URL="redis://<user>:<password>@<host>:<port>/<db>"
export CLAWHUNT_TEST_DATABASE_URL="postgresql+psycopg://<user>:<password>@<host>:<port>/<test_db>"
```

## 4. 启动

```bash
alembic upgrade head
uvicorn app.asgi:app --port <port>
```

`app/asgi.py` 在导入时就调用 `load_settings()`，环境变量不齐时导入即失败。

种子数据（给某个租户切片铺 8 个默认入口格，幂等）：

```bash
python -m seeds <org_id> <site_id>
```

## 5. 管理接口

所有接口都需要权限点 `mini_home.manage`，并要求请求头 `X-Org-Id`、
`X-Site-Id`（UUID，缺失或非法返回 422）。跨租户访问返回 404，不做任何写入。

| 方法 | 路径 | 说明 |
| --- | --- | --- |
| GET | `/api/admin/mini-home/entries` | 入口格列表 |
| POST | `/api/admin/mini-home/entries` | 新建入口格 |
| PATCH | `/api/admin/mini-home/entries/{id}` | 修改入口格 |
| DELETE | `/api/admin/mini-home/entries/{id}` | 软删除入口格 |
| PUT | `/api/admin/mini-home/entries/sort` | 按 `ids[]` 顺序批量改排序 |
| GET | `/api/admin/mini-home/banners` | 轮播列表 |
| POST | `/api/admin/mini-home/banners` | 新建轮播 |
| PATCH | `/api/admin/mini-home/banners/{id}` | 修改轮播 |
| DELETE | `/api/admin/mini-home/banners/{id}` | 软删除轮播 |

### 业务规则

1. 同一时刻启用的入口格最多 8 个（2 行 × 4 列），超出返回 422，
   错误码 `entry_limit_exceeded`。
2. 启用的轮播最多 5 张，超出返回 422，错误码 `banner_limit_exceeded`。
3. `start_at` 必须早于 `end_at`，否则返回 422，错误码 `time_window_invalid`。
4. `target_path` 必须命中页面白名单，否则返回 422，错误码
   `target_path_not_allowed`。
5. 任一写操作（新增、修改、删除、批量排序）之后都会删除首页缓存键
   `mini:home:{org_id}:*`，并把 `mini:homever:{org_id}:{site_id}` 版本号自增，
   保证带版本号的旧快照也不会被再次命中。删除用 `SCAN` + `DEL`，不是原子
   操作：`HomeCache.invalidate` 在扫描结束后重读版本号，若扫描期间有写入
   改了它就把扫描再来一轮，最多 `MAX_SCAN_ROUNDS`（3）轮。版本号单调递增
   已经让旧快照不可能命中，重试只是补上固定键的窗口，所以最坏多发一次失效，
   不会死循环。

### 页面白名单

`app/paths.py` 只放行下列包前缀下的路径，且路径段只能是小写字母、数字、
下划线与短横线：

```text
pages/  pkg-resource/  pkg-activity/  pkg-course/  pkg-member/
```

`http:`、`https:`、`javascript:`、`wx:` 等任何带协议的写法、协议相对写法
`//host/x`、上级穿越 `..`、以及以 `/` 开头的绝对路径都会被拒绝。

## 6. 对接点说明

本单依赖 S2-IAM（身份、角色与数据范围）。IAM 服务由其它工单交付，
当前用接口桩先行：

* `app/iam.py` 定义 `IamGateway` 协议与 `HeaderIamStub` 实现；
* 桩实现从 `X-Permissions` 请求头读取权限点列表（逗号分隔）；
* `app/authz.py:require_mini_home_manage` 只依赖 `IamGateway` 协议；
* 上线时把 `HeaderIamStub` 换成调用 S2-IAM 权限查询的真实网关即可，
  业务代码与接口路径都不用改（`app/authz.py:set_gateway` 用于注入）。

Redis 同理：`app/cache.py:HomeCache` 只依赖 `incr` / `get` / `scan_iter` /
`delete` 四个方法，生产用真实 redis 客户端，测试用内存假实现，失效逻辑
完全一致。

## 7. 测试

```bash
export CLAWHUNT_TEST_DATABASE_URL="postgresql+psycopg://<user>:<password>@<host>:<port>/<test_db>"
pytest -q
```

测试会在目标库上建表、清表并跑完 62 条用例。真实输出见
`docs/checks/pytest-full.log` 与 `docs/checks/junit.xml`。

逐文件用例数：

| 文件 | 用例数 | 覆盖点 |
| --- | --- | --- |
| `tests/test_config.py` | 4 | 配置缺失即失败 |
| `tests/test_paths_whitelist.py` | 17 | 白名单正反例 |
| `tests/test_models_constraints.py` | 5 | 表约束与审计列 |
| `tests/test_entry_limit.py` | 8 | 入口格限额、并发与事务锁释放 |
| `tests/test_target_path.py` | 9 | 非法路径 422 |
| `tests/test_banner_limit.py` | 4 | 轮播限额与时间窗 |
| `tests/test_cache_invalidation.py` | 4 | 写后删缓存键与扫描竞态重试 |
| `tests/test_identity_tenant.py` | 6 | 租户头与权限点 |
| `tests/test_migration.py` | 2 | 迁移升降级与漂移检查 |
| `tests/test_seed.py` | 3 | 种子数据 |

## 8. 迁移

```bash
alembic upgrade head
alembic downgrade -1
alembic check
```

`downgrade -1` 会删掉两张表和枚举类型，真实输出见
`docs/checks/alembic-upgrade.log` 与 `docs/checks/alembic-downgrade.log`。

## 9. 目录结构

```text
app/
  api/home.py          管理接口路由
  services/home_layout.py 业务规则（限额 / 白名单 / 时间窗 / 排序）
  models.py            两张表的 ORM 定义
  paths.py             页面白名单
  cache.py             首页缓存失效
  iam.py               S2-IAM 接口桩
  authz.py             权限点校验
  identity.py          租户请求头解析
  config.py            环境变量配置
  errors.py            领域错误与 HTTP 状态映射
alembic/versions/0001_home_layout.py  可回滚迁移
seeds/default_entries.py            8 个默认入口格
tests/                              pytest 用例
docs/checks/                        实跑证据日志
```

## 10. 数据与保密

仓库内只有虚构数据，没有任何真实企业或个人信息。