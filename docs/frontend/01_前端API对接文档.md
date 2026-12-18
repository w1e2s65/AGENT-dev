# 前端 API 详细文档（V2.1，由真实 OpenAPI 生成）

> 生成方式：从当前 FastAPI 实例导出的 `openapi.json` 自动生成，接口/字段/参数与源码一致。
> 通用约定（鉴权/幂等/枚举）见 `00_前端必读.md` 与 `04_前端字段字典.md`。
> 每个接口的字段“必填”以 Pydantic 校验为准；`request_id` 规范见必读文档。


## 系统

### Root

- **接口名称**：Root
- **接口用途**：—
- **方法/路径**：`GET /`
- **是否需要登录**：是（鉴权开启时；未开启鉴权的本地演示环境免登录）
- **允许角色**：见“权限”行或接口总览（写操作默认管理员，库存类操作员及以上）
- **响应 200**：Successful Response

### 后端健康检查（含数据库连接检查）

- **接口名称**：后端健康检查（含数据库连接检查）
- **接口用途**：—
- **方法/路径**：`GET /api/health`
- **是否需要登录**：是（鉴权开启时；未开启鉴权的本地演示环境免登录）
- **允许角色**：见“权限”行或接口总览（写操作默认管理员，库存类操作员及以上）
- **响应 200**：Successful Response


## 登录

### 登录获取令牌（鉴权开启时用）

- **接口名称**：登录获取令牌（鉴权开启时用）
- **接口用途**：—
- **方法/路径**：`POST /api/auth/login`
- **是否需要登录**：是（鉴权开启时；未开启鉴权的本地演示环境免登录）
- **允许角色**：见“权限”行或接口总览（写操作默认管理员，库存类操作员及以上）

**Body 参数（`LoginBody`，Content-Type: application/json）**：

| 字段 | 类型 | 必填 | 含义 | 默认/取值 |
|---|---|---|---|---|
| username | string | 是 |  |  |
| password | string | 是 |  |  |

**请求示例**：
```json
{
  "username": "xiaowang",
  "password": "op123"
}
```
- **响应 200**：Successful Response（结构 LoginResult）
- **响应 422**：Validation Error（结构 HTTPValidationError）

### 当前登录用户（从可信身份获取，不信任请求体）

- **接口名称**：当前登录用户（从可信身份获取，不信任请求体）
- **接口用途**：—
- **方法/路径**：`GET /api/auth/me`
- **是否需要登录**：是（鉴权开启时；未开启鉴权的本地演示环境免登录）
- **允许角色**：见“权限”行或接口总览（写操作默认管理员，库存类操作员及以上）
- **响应 200**：Successful Response


## 用户管理

### 用户列表

- **接口名称**：用户列表
- **接口用途**：—
- **方法/路径**：`GET /api/users`
- **是否需要登录**：是（鉴权开启时；未开启鉴权的本地演示环境免登录）
- **允许角色**：见“权限”行或接口总览（写操作默认管理员，库存类操作员及以上）
- **响应 200**：Successful Response

### 新增用户

- **接口名称**：新增用户
- **接口用途**：—
- **方法/路径**：`POST /api/users`
- **是否需要登录**：是（鉴权开启时；未开启鉴权的本地演示环境免登录）
- **允许角色**：见“权限”行或接口总览（写操作默认管理员，库存类操作员及以上）

**Body 参数（`UserCreate`，Content-Type: application/json）**：

| 字段 | 类型 | 必填 | 含义 | 默认/取值 |
|---|---|---|---|---|
| username | string | 是 |  |  |
| password | string | 是 | 初始密码（首次登录建议修改） |  |
| real_name | number/string | 否 |  |  |
| role | integer | 否 | 1=管理员 2=操作员 3=查询员 | 3 |
| remark | number/string | 否 |  |  |
- **响应 201**：Successful Response（结构 UserOut）
- **响应 422**：Validation Error（结构 HTTPValidationError）

### 编辑用户（姓名/角色）

- **接口名称**：编辑用户（姓名/角色）
- **接口用途**：—
- **方法/路径**：`PUT /api/users/{user_id}`
- **是否需要登录**：是（鉴权开启时；未开启鉴权的本地演示环境免登录）
- **允许角色**：见“权限”行或接口总览（写操作默认管理员，库存类操作员及以上）

| 参数 | 位置 | 类型 | 必填 | 说明 |
|---|---|---|---|---|
| user_id | path | integer | 是 |  |

**Body 参数（`UserUpdate`，Content-Type: application/json）**：

| 字段 | 类型 | 必填 | 含义 | 默认/取值 |
|---|---|---|---|---|
| real_name | number/string | 否 |  |  |
| role | number/string | 否 |  |  |
| remark | number/string | 否 |  |  |
- **响应 200**：Successful Response（结构 UserOut）
- **响应 422**：Validation Error（结构 HTTPValidationError）

### 停用用户（立即失去访问权限）

- **接口名称**：停用用户（立即失去访问权限）
- **接口用途**：—
- **方法/路径**：`POST /api/users/{user_id}/disable`
- **是否需要登录**：是（鉴权开启时；未开启鉴权的本地演示环境免登录）
- **允许角色**：见“权限”行或接口总览（写操作默认管理员，库存类操作员及以上）

| 参数 | 位置 | 类型 | 必填 | 说明 |
|---|---|---|---|---|
| user_id | path | integer | 是 |  |
- **响应 200**：Successful Response（结构 UserOut）
- **响应 422**：Validation Error（结构 HTTPValidationError）

### 启用用户

- **接口名称**：启用用户
- **接口用途**：—
- **方法/路径**：`POST /api/users/{user_id}/enable`
- **是否需要登录**：是（鉴权开启时；未开启鉴权的本地演示环境免登录）
- **允许角色**：见“权限”行或接口总览（写操作默认管理员，库存类操作员及以上）

| 参数 | 位置 | 类型 | 必填 | 说明 |
|---|---|---|---|---|
| user_id | path | integer | 是 |  |
- **响应 200**：Successful Response（结构 UserOut）
- **响应 422**：Validation Error（结构 HTTPValidationError）

### 重置密码

- **接口名称**：重置密码
- **接口用途**：—
- **方法/路径**：`POST /api/users/{user_id}/reset-password`
- **是否需要登录**：是（鉴权开启时；未开启鉴权的本地演示环境免登录）
- **允许角色**：见“权限”行或接口总览（写操作默认管理员，库存类操作员及以上）

| 参数 | 位置 | 类型 | 必填 | 说明 |
|---|---|---|---|---|
| user_id | path | integer | 是 |  |

**Body 参数（`UserResetPassword`，Content-Type: application/json）**：

| 字段 | 类型 | 必填 | 含义 | 默认/取值 |
|---|---|---|---|---|
| new_password | string | 是 |  |  |
- **响应 200**：Successful Response（结构 UserOut）
- **响应 422**：Validation Error（结构 HTTPValidationError）


## 标准物质

### 物资列表（支持关键字搜索）

- **接口名称**：物资列表（支持关键字搜索）
- **接口用途**：—
- **方法/路径**：`GET /api/materials`
- **是否需要登录**：是（鉴权开启时；未开启鉴权的本地演示环境免登录）
- **允许角色**：见“权限”行或接口总览（写操作默认管理员，库存类操作员及以上）

| 参数 | 位置 | 类型 | 必填 | 说明 |
|---|---|---|---|---|
| keyword | query | string（默认 ） | 否 | 按编号/名称/CAS模糊搜索 |
| status | query | integer（默认 0） | 否 | 0=全部 1=在用 2=停用 |
- **响应 200**：Successful Response
- **响应 422**：Validation Error（结构 HTTPValidationError）

### 新增标准物质

- **接口名称**：新增标准物质
- **接口用途**：—
- **方法/路径**：`POST /api/materials`
- **是否需要登录**：是（鉴权开启时；未开启鉴权的本地演示环境免登录）
- **允许角色**：见“权限”行或接口总览（写操作默认管理员，库存类操作员及以上）

**Body 参数（`MaterialCreate`，Content-Type: application/json）**：

| 字段 | 类型 | 必填 | 含义 | 默认/取值 |
|---|---|---|---|---|
| code | number/string | 否 | 标准物质编号，如 GBW(E) 130103 |  |
| name | string | 是 | 中文名称 |  |
| name_en | number/string | 否 |  |  |
| cas_no | number/string | 否 |  |  |
| standard_value | number/string | 否 | 标准值（物质默认定值），支持高精度 |  |
| value_unit | number/string | 否 |  |  |
| rel_uncertainty | number/string | 否 |  |  |
| uncertainty_note | number/string | 否 |  |  |
| category | number/string | 否 |  |  |
| producer | number/string | 否 |  |  |
| producer_phone | number/string | 否 |  |  |
| pack_spec | number/string | 否 |  |  |
| storage_condition | number/string | 否 |  |  |
| usage_note | number/string | 否 |  |  |
| min_sample_amount | number/string | 否 |  |  |
| traceability_info | number/string | 否 |  |  |
| hazard_note | number/string | 否 |  |  |
| remark | number/string | 否 |  |  |
| min_stock_quantity | number/string | 否 | 物质级库存下限 |  |
| min_stock_unit | number/string | 否 |  |  |
| purchase_unit | number/string | 否 | 采购计量单位，如 瓶 |  |
| purchase_pack_size | number/string | 否 | 每包装数量 | 1 |
| opened_shelf_life_days | number/string | 否 | 开瓶后有效期（天） |  |
| verification_status | number/string | 否 | pending/certificate_verified/verified | pending |
| data_source | number/string | 否 |  |  |

**请求示例**：
```json
{
  "code": "GBW(E) 130103",
  "name": "无水乙醇中甲基对硫磷",
  "standard_value": "10.3",
  "value_unit": "ng/µL",
  "verification_status": "certificate_verified",
  "data_source": "manual"
}
```
- **响应 201**：Successful Response
- **响应 422**：Validation Error（结构 HTTPValidationError）

### 物资详情

- **接口名称**：物资详情
- **接口用途**：—
- **方法/路径**：`GET /api/materials/{material_id}`
- **是否需要登录**：是（鉴权开启时；未开启鉴权的本地演示环境免登录）
- **允许角色**：见“权限”行或接口总览（写操作默认管理员，库存类操作员及以上）

| 参数 | 位置 | 类型 | 必填 | 说明 |
|---|---|---|---|---|
| material_id | path | integer | 是 |  |
- **响应 200**：Successful Response
- **响应 422**：Validation Error（结构 HTTPValidationError）

### 编辑物资（只改提交的字段）

- **接口名称**：编辑物资（只改提交的字段）
- **接口用途**：—
- **方法/路径**：`PUT /api/materials/{material_id}`
- **是否需要登录**：是（鉴权开启时；未开启鉴权的本地演示环境免登录）
- **允许角色**：见“权限”行或接口总览（写操作默认管理员，库存类操作员及以上）

| 参数 | 位置 | 类型 | 必填 | 说明 |
|---|---|---|---|---|
| material_id | path | integer | 是 |  |

**Body 参数（`MaterialUpdate`，Content-Type: application/json）**：

| 字段 | 类型 | 必填 | 含义 | 默认/取值 |
|---|---|---|---|---|
| code | number/string | 否 |  |  |
| name | number/string | 否 |  |  |
| name_en | number/string | 否 |  |  |
| cas_no | number/string | 否 |  |  |
| standard_value | number/string | 否 |  |  |
| value_unit | number/string | 否 |  |  |
| rel_uncertainty | number/string | 否 |  |  |
| uncertainty_note | number/string | 否 |  |  |
| category | number/string | 否 |  |  |
| producer | number/string | 否 |  |  |
| producer_phone | number/string | 否 |  |  |
| pack_spec | number/string | 否 |  |  |
| storage_condition | number/string | 否 |  |  |
| usage_note | number/string | 否 |  |  |
| min_sample_amount | number/string | 否 |  |  |
| traceability_info | number/string | 否 |  |  |
| hazard_note | number/string | 否 |  |  |
| remark | number/string | 否 |  |  |
| min_stock_quantity | number/string | 否 |  |  |
| min_stock_unit | number/string | 否 |  |  |
| purchase_unit | number/string | 否 |  |  |
| purchase_pack_size | number/string | 否 |  |  |
| opened_shelf_life_days | number/string | 否 |  |  |
| opened_shelf_life_hours | number/string | 否 |  |  |
| opening_policy | number/string | 否 | single_use/immediate_use/time_limited/reusable/unknown |  |
| opening_rule_source | number/string | 否 |  |  |
| opening_rule_verified | number/string | 否 |  |  |
| verification_status | number/string | 否 |  |  |
| data_source | number/string | 否 |  |  |
- **响应 200**：Successful Response
- **响应 422**：Validation Error（结构 HTTPValidationError）

### 删除物资（仅限还没建过批次的；用过的请停用）

- **接口名称**：删除物资（仅限还没建过批次的；用过的请停用）
- **接口用途**：—
- **方法/路径**：`DELETE /api/materials/{material_id}`
- **是否需要登录**：是（鉴权开启时；未开启鉴权的本地演示环境免登录）
- **允许角色**：见“权限”行或接口总览（写操作默认管理员，库存类操作员及以上）

| 参数 | 位置 | 类型 | 必填 | 说明 |
|---|---|---|---|---|
| material_id | path | integer | 是 |  |
- **响应 200**：Successful Response
- **响应 422**：Validation Error（结构 HTTPValidationError）

### 标准物质全生命周期追溯

- **接口名称**：标准物质全生命周期追溯
- **接口用途**：—
- **方法/路径**：`GET /api/materials/{material_id}/trace`
- **是否需要登录**：是（鉴权开启时；未开启鉴权的本地演示环境免登录）
- **允许角色**：见“权限”行或接口总览（写操作默认管理员，库存类操作员及以上）

| 参数 | 位置 | 类型 | 必填 | 说明 |
|---|---|---|---|---|
| material_id | path | integer | 是 |  |
- **响应 200**：Successful Response
- **响应 422**：Validation Error（结构 HTTPValidationError）

### 物质数据来源追溯（原始证书/考核证书/页码/表格）

- **接口名称**：物质数据来源追溯（原始证书/考核证书/页码/表格）
- **接口用途**：—
- **方法/路径**：`GET /api/materials/{material_id}/traceability`
- **是否需要登录**：是（鉴权开启时；未开启鉴权的本地演示环境免登录）
- **允许角色**：见“权限”行或接口总览（写操作默认管理员，库存类操作员及以上）

| 参数 | 位置 | 类型 | 必填 | 说明 |
|---|---|---|---|---|
| material_id | path | integer | 是 |  |
- **响应 200**：Successful Response
- **响应 422**：Validation Error（结构 HTTPValidationError）

### 多组分物质的组分及定值（含证书版本区分）

- **接口名称**：多组分物质的组分及定值（含证书版本区分）
- **接口用途**：—
- **方法/路径**：`GET /api/materials/{material_id}/components`
- **是否需要登录**：是（鉴权开启时；未开启鉴权的本地演示环境免登录）
- **允许角色**：见“权限”行或接口总览（写操作默认管理员，库存类操作员及以上）

| 参数 | 位置 | 类型 | 必填 | 说明 |
|---|---|---|---|---|
| material_id | path | integer | 是 |  |
- **响应 200**：Successful Response
- **响应 422**：Validation Error（结构 HTTPValidationError）

### 停用物资（下架，不删除历史数据）

- **接口名称**：停用物资（下架，不删除历史数据）
- **接口用途**：—
- **方法/路径**：`POST /api/materials/{material_id}/disable`
- **是否需要登录**：是（鉴权开启时；未开启鉴权的本地演示环境免登录）
- **允许角色**：见“权限”行或接口总览（写操作默认管理员，库存类操作员及以上）

| 参数 | 位置 | 类型 | 必填 | 说明 |
|---|---|---|---|---|
| material_id | path | integer | 是 |  |
- **响应 200**：Successful Response
- **响应 422**：Validation Error（结构 HTTPValidationError）

### 启用物资（恢复在用）

- **接口名称**：启用物资（恢复在用）
- **接口用途**：—
- **方法/路径**：`POST /api/materials/{material_id}/enable`
- **是否需要登录**：是（鉴权开启时；未开启鉴权的本地演示环境免登录）
- **允许角色**：见“权限”行或接口总览（写操作默认管理员，库存类操作员及以上）

| 参数 | 位置 | 类型 | 必填 | 说明 |
|---|---|---|---|---|
| material_id | path | integer | 是 |  |
- **响应 200**：Successful Response
- **响应 422**：Validation Error（结构 HTTPValidationError）


## 批次

### 批次列表（含物资编号/名称）

- **接口名称**：批次列表（含物资编号/名称）
- **接口用途**：—
- **方法/路径**：`GET /api/batches`
- **是否需要登录**：是（鉴权开启时；未开启鉴权的本地演示环境免登录）
- **允许角色**：见“权限”行或接口总览（写操作默认管理员，库存类操作员及以上）

| 参数 | 位置 | 类型 | 必填 | 说明 |
|---|---|---|---|---|
| material_id | query | integer（默认 0） | 否 | 按物资过滤，0=全部 |
| keyword | query | string（默认 ） | 否 | 按批次号模糊搜索 |
- **响应 200**：Successful Response
- **响应 422**：Validation Error（结构 HTTPValidationError）

### 新增批次（自动建一条待盘点库存卡）

- **接口名称**：新增批次（自动建一条待盘点库存卡）
- **接口用途**：—
- **方法/路径**：`POST /api/batches`
- **是否需要登录**：是（鉴权开启时；未开启鉴权的本地演示环境免登录）
- **允许角色**：见“权限”行或接口总览（写操作默认管理员，库存类操作员及以上）

**Body 参数（`BatchCreate`，Content-Type: application/json）**：

| 字段 | 类型 | 必填 | 含义 | 默认/取值 |
|---|---|---|---|---|
| material_id | integer | 是 | 所属标准物质 id |  |
| batch_no | string | 是 | 批次号（字符串，保留前导零） |  |
| certification_date | number/string | 否 |  |  |
| expiry_date | number/string | 否 |  |  |
| verification_status | number/string | 否 |  | pending |
| data_source | number/string | 否 |  |  |
| remark | number/string | 否 |  |  |

**请求示例**：
```json
{
  "material_id": 1,
  "batch_no": "2506",
  "certification_date": "2025-04-04",
  "expiry_date": "2027-04-03",
  "verification_status": "certificate_verified"
}
```
- **响应 201**：Successful Response（结构 BatchOut）
- **响应 422**：Validation Error（结构 HTTPValidationError）

### 批次全生命周期追溯

- **接口名称**：批次全生命周期追溯
- **接口用途**：—
- **方法/路径**：`GET /api/batches/{batch_id}/trace`
- **是否需要登录**：是（鉴权开启时；未开启鉴权的本地演示环境免登录）
- **允许角色**：见“权限”行或接口总览（写操作默认管理员，库存类操作员及以上）

| 参数 | 位置 | 类型 | 必填 | 说明 |
|---|---|---|---|---|
| batch_id | path | integer | 是 |  |
- **响应 200**：Successful Response
- **响应 422**：Validation Error（结构 HTTPValidationError）

### 批次数据来源追溯（原始证书/页码/表格/提取方式）

- **接口名称**：批次数据来源追溯（原始证书/页码/表格/提取方式）
- **接口用途**：—
- **方法/路径**：`GET /api/batches/{batch_id}/traceability`
- **是否需要登录**：是（鉴权开启时；未开启鉴权的本地演示环境免登录）
- **允许角色**：见“权限”行或接口总览（写操作默认管理员，库存类操作员及以上）

| 参数 | 位置 | 类型 | 必填 | 说明 |
|---|---|---|---|---|
| batch_id | path | integer | 是 |  |
- **响应 200**：Successful Response
- **响应 422**：Validation Error（结构 HTTPValidationError）

### 编辑批次（只改提交的字段；行锁防并发冲突）

- **接口名称**：编辑批次（只改提交的字段；行锁防并发冲突）
- **接口用途**：—
- **方法/路径**：`PUT /api/batches/{batch_id}`
- **是否需要登录**：是（鉴权开启时；未开启鉴权的本地演示环境免登录）
- **允许角色**：见“权限”行或接口总览（写操作默认管理员，库存类操作员及以上）

| 参数 | 位置 | 类型 | 必填 | 说明 |
|---|---|---|---|---|
| batch_id | path | integer | 是 |  |

**Body 参数（`BatchUpdate`，Content-Type: application/json）**：

| 字段 | 类型 | 必填 | 含义 | 默认/取值 |
|---|---|---|---|---|
| batch_no | number/string | 否 |  |  |
| certification_date | number/string | 否 |  |  |
| expiry_date | number/string | 否 |  |  |
| verification_status | number/string | 否 |  |  |
| data_source | number/string | 否 |  |  |
| remark | number/string | 否 |  |  |
| storage_condition | number/string | 否 |  |  |
| usage_note | number/string | 否 |  |  |
| opening_policy | number/string | 否 | single_use/immediate_use/time_limited/reusable/unknown |  |
| opened_shelf_life_hours | number/string | 否 |  |  |
| opened_shelf_life_minutes | number/string | 否 |  |  |
| opening_rule_source | number/string | 否 |  |  |
| opening_rule_verified | number/string | 否 |  |  |
| min_sample_value | number/string | 否 |  |  |
| min_sample_unit | number/string | 否 |  |  |
| min_sample_source | number/string | 否 |  |  |
| min_sample_page | number/string | 否 |  |  |
- **响应 200**：Successful Response（结构 BatchOut）
- **响应 422**：Validation Error（结构 HTTPValidationError）

### 删除批次（仅限从没动过库存的；有流水请停用）

- **接口名称**：删除批次（仅限从没动过库存的；有流水请停用）
- **接口用途**：—
- **方法/路径**：`DELETE /api/batches/{batch_id}`
- **是否需要登录**：是（鉴权开启时；未开启鉴权的本地演示环境免登录）
- **允许角色**：见“权限”行或接口总览（写操作默认管理员，库存类操作员及以上）

| 参数 | 位置 | 类型 | 必填 | 说明 |
|---|---|---|---|---|
| batch_id | path | integer | 是 |  |
- **响应 200**：Successful Response
- **响应 422**：Validation Error（结构 HTTPValidationError）

### 停用批次（不再参与预警，不删历史）

- **接口名称**：停用批次（不再参与预警，不删历史）
- **接口用途**：—
- **方法/路径**：`POST /api/batches/{batch_id}/disable`
- **是否需要登录**：是（鉴权开启时；未开启鉴权的本地演示环境免登录）
- **允许角色**：见“权限”行或接口总览（写操作默认管理员，库存类操作员及以上）

| 参数 | 位置 | 类型 | 必填 | 说明 |
|---|---|---|---|---|
| batch_id | path | integer | 是 |  |
- **响应 200**：Successful Response（结构 BatchOut）
- **响应 422**：Validation Error（结构 HTTPValidationError）

### 启用批次（恢复在用）

- **接口名称**：启用批次（恢复在用）
- **接口用途**：—
- **方法/路径**：`POST /api/batches/{batch_id}/enable`
- **是否需要登录**：是（鉴权开启时；未开启鉴权的本地演示环境免登录）
- **允许角色**：见“权限”行或接口总览（写操作默认管理员，库存类操作员及以上）

| 参数 | 位置 | 类型 | 必填 | 说明 |
|---|---|---|---|---|
| batch_id | path | integer | 是 |  |
- **响应 200**：Successful Response（结构 BatchOut）
- **响应 422**：Validation Error（结构 HTTPValidationError）

### 批次定值列表（多组分/多波长/多温度）

- **接口名称**：批次定值列表（多组分/多波长/多温度）
- **接口用途**：—
- **方法/路径**：`GET /api/batches/{batch_id}/values`
- **是否需要登录**：是（鉴权开启时；未开启鉴权的本地演示环境免登录）
- **允许角色**：见“权限”行或接口总览（写操作默认管理员，库存类操作员及以上）

| 参数 | 位置 | 类型 | 必填 | 说明 |
|---|---|---|---|---|
| batch_id | path | integer | 是 |  |
- **响应 200**：Successful Response
- **响应 422**：Validation Error（结构 HTTPValidationError）

### 新增/覆盖批次定值（同键覆盖）

- **接口名称**：新增/覆盖批次定值（同键覆盖）
- **接口用途**：—
- **方法/路径**：`POST /api/batches/{batch_id}/values`
- **是否需要登录**：是（鉴权开启时；未开启鉴权的本地演示环境免登录）
- **允许角色**：见“权限”行或接口总览（写操作默认管理员，库存类操作员及以上）

| 参数 | 位置 | 类型 | 必填 | 说明 |
|---|---|---|---|---|
| batch_id | path | integer | 是 |  |

**Body 参数（`BatchValueCreate`，Content-Type: application/json）**：

| 字段 | 类型 | 必填 | 含义 | 默认/取值 |
|---|---|---|---|---|
| component | number/string | 否 |  |  |
| standard_value | number/string | 是 | 标准值，支持 1.00×10^-7 级别精度 |  |
| value_unit | number/string | 否 |  |  |
| uncertainty | number/string | 否 |  |  |
| uncertainty_type | number/string | 否 | relative/expanded |  |
| uncertainty_unit | number/string | 否 |  |  |
| coverage_factor | number/string | 否 |  |  |
| wavelength | number/string | 否 |  |  |
| temperature | number/string | 否 |  |  |
| condition_note | number/string | 否 |  |  |
| source | number/string | 否 |  | manual |
| verification_status | number/string | 否 |  | pending |
- **响应 201**：Successful Response（结构 BatchValueOut）
- **响应 422**：Validation Error（结构 HTTPValidationError）

### 删除批次定值记录

- **接口名称**：删除批次定值记录
- **接口用途**：—
- **方法/路径**：`DELETE /api/batches/{batch_id}/values/{value_id}`
- **是否需要登录**：是（鉴权开启时；未开启鉴权的本地演示环境免登录）
- **允许角色**：见“权限”行或接口总览（写操作默认管理员，库存类操作员及以上）

| 参数 | 位置 | 类型 | 必填 | 说明 |
|---|---|---|---|---|
| batch_id | path | integer | 是 |  |
| value_id | path | integer | 是 |  |
- **响应 200**：Successful Response
- **响应 422**：Validation Error（结构 HTTPValidationError）


## 库存

### 库存列表（批次维度，含效期天数与核验/盘点状态）

- **接口名称**：库存列表（批次维度，含效期天数与核验/盘点状态）
- **接口用途**：—
- **方法/路径**：`GET /api/stock`
- **是否需要登录**：是（鉴权开启时；未开启鉴权的本地演示环境免登录）
- **允许角色**：见“权限”行或接口总览（写操作默认管理员，库存类操作员及以上）

| 参数 | 位置 | 类型 | 必填 | 说明 |
|---|---|---|---|---|
| keyword | query | string（默认 ） | 否 | 按编号/名称搜索 |
- **响应 200**：Successful Response
- **响应 422**：Validation Error（结构 HTTPValidationError）

### 入库（幂等 request_id 可选；验证物质/批次状态）

- **接口名称**：入库（幂等 request_id 可选；验证物质/批次状态）
- **接口用途**：—
- **方法/路径**：`POST /api/stock/in`
- **是否需要登录**：是（鉴权开启时；未开启鉴权的本地演示环境免登录）
- **允许角色**：见“权限”行或接口总览（写操作默认管理员，库存类操作员及以上）

**Body 参数（`StockInCreate`，Content-Type: application/json）**：

| 字段 | 类型 | 必填 | 含义 | 默认/取值 |
|---|---|---|---|---|
| batch_id | integer | 是 |  |  |
| quantity | integer | 是 | 入库数量（瓶） |  |
| operator | number/string | 否 | 【兼容旧字段】实际经手人，审计以登录用户为准 |  |
| handled_by | number/string | 否 | 实际经手人 |  |
| purpose | number/string | 否 |  |  |
| request_id | number/string | 否 | 幂等ID（可选）。前端/Agent 新调用推荐每次业务操作生成一个 UUID；网络重试必须复用同一个 request_id（同键同参数返回原始结果，同键不同参数返回409）；不传 request_id 时无法保证重试幂等 |  |

**请求示例**：
```json
{
  "batch_id": 1,
  "quantity": 3,
  "handled_by": "王小明",
  "purpose": "采购到货",
  "request_id": "uuid-示例"
}
```
- **响应 200**：Successful Response（结构 StockChangeResult）
- **响应 422**：Validation Error（结构 HTTPValidationError）

### 领用/出库（整瓶；过期/停用/未核验/待盘点禁止出库；幂等）

- **接口名称**：领用/出库（整瓶；过期/停用/未核验/待盘点禁止出库；幂等）
- **接口用途**：—
- **方法/路径**：`POST /api/stock/out`
- **是否需要登录**：是（鉴权开启时；未开启鉴权的本地演示环境免登录）
- **允许角色**：见“权限”行或接口总览（写操作默认管理员，库存类操作员及以上）

**Body 参数（`StockOutCreate`，Content-Type: application/json）**：

| 字段 | 类型 | 必填 | 含义 | 默认/取值 |
|---|---|---|---|---|
| batch_id | integer | 是 |  |  |
| quantity | integer | 是 | 领用数量（瓶） |  |
| operator | number/string | 否 | 【兼容旧字段】实际经手人，审计以登录用户为准 |  |
| handled_by | number/string | 否 |  |  |
| purpose | number/string | 否 |  |  |
| task | number/string | 否 | 关联的检定/校准任务 |  |
| request_id | number/string | 否 | 幂等ID（可选）。前端/Agent 新调用推荐每次业务操作生成一个 UUID；网络重试必须复用同一个 request_id（同键同参数返回原始结果，同键不同参数返回409）；不传 request_id 时无法保证重试幂等 |  |

**请求示例**：
```json
{
  "batch_id": 1,
  "quantity": 1,
  "handled_by": "王小明",
  "purpose": "检定领用",
  "task": "某公司气相色谱仪检定",
  "request_id": "uuid-示例"
}
```
- **响应 200**：Successful Response（结构 StockChangeResult）
- **响应 422**：Validation Error（结构 HTTPValidationError）

### 实际用量扣减（container 模式按 mL/g/mg 扣减；bottle 模式同整瓶领用）

- **接口名称**：实际用量扣减（container 模式按 mL/g/mg 扣减；bottle 模式同整瓶领用）
- **接口用途**：—
- **方法/路径**：`POST /api/stock/consume`
- **是否需要登录**：是（鉴权开启时；未开启鉴权的本地演示环境免登录）
- **允许角色**：见“权限”行或接口总览（写操作默认管理员，库存类操作员及以上）

**Body 参数（`StockConsumeCreate`，Content-Type: application/json）**：

| 字段 | 类型 | 必填 | 含义 | 默认/取值 |
|---|---|---|---|---|
| batch_id | number/string | 否 | 批次id（bottle 模式） |  |
| container_id | number/string | 否 | 容器id（container 模式，二选一） |  |
| quantity | number/string | 是 | 使用量（大于0，不能超过可用余量） |  |
| operator | number/string | 否 | 【兼容旧字段】 |  |
| handled_by | number/string | 否 |  |  |
| purpose | number/string | 否 |  |  |
| task | number/string | 否 |  |  |
| request_id | number/string | 否 | 幂等ID（可选）。前端/Agent 新调用推荐每次业务操作生成一个 UUID；网络重试必须复用同一个 request_id（同键同参数返回原始结果，同键不同参数返回409）；不传 request_id 时无法保证重试幂等 |  |

**请求示例**：
```json
{
  "container_id": 1,
  "quantity": "5",
  "purpose": "检定使用",
  "task": "某公司液相色谱仪检定",
  "request_id": "uuid-示例"
}
```
- **响应 200**：Successful Response（结构 StockChangeResult）
- **响应 422**：Validation Error（结构 HTTPValidationError）

### 盘点确认（批次整瓶或容器余量；原因必填，记录流水）

- **接口名称**：盘点确认（批次整瓶或容器余量；原因必填，记录流水）
- **接口用途**：—
- **方法/路径**：`POST /api/stock/check`
- **是否需要登录**：是（鉴权开启时；未开启鉴权的本地演示环境免登录）
- **允许角色**：见“权限”行或接口总览（写操作默认管理员，库存类操作员及以上）

**Body 参数（`StockCheckCreate`，Content-Type: application/json）**：

| 字段 | 类型 | 必填 | 含义 | 默认/取值 |
|---|---|---|---|---|
| batch_id | number/string | 否 |  |  |
| container_id | number/string | 否 |  |  |
| counted_quantity | number/string | 是 | 盘点数量（批次=瓶数；容器=实际余量） |  |
| min_quantity | number/string | 否 | （仅批次盘点）同时更新库存下限 |  |
| location | number/string | 否 |  |  |
| reason | string | 是 | 盘点原因（必填） |  |
| request_id | number/string | 否 | 幂等ID（可选）。前端/Agent 新调用推荐每次业务操作生成一个 UUID；网络重试必须复用同一个 request_id（同键同参数返回原始结果，同键不同参数返回409）；不传 request_id 时无法保证重试幂等 |  |

**请求示例**：
```json
{
  "batch_id": 1,
  "counted_quantity": 10,
  "min_quantity": 2,
  "reason": "实际盘点"
}
```
- **响应 200**：Successful Response（结构 StockChangeResult）
- **响应 422**：Validation Error（结构 HTTPValidationError）

### 报废（原因必填，记录流水）

- **接口名称**：报废（原因必填，记录流水）
- **接口用途**：—
- **方法/路径**：`POST /api/stock/scrap`
- **是否需要登录**：是（鉴权开启时；未开启鉴权的本地演示环境免登录）
- **允许角色**：见“权限”行或接口总览（写操作默认管理员，库存类操作员及以上）

**Body 参数（`StockScrapCreate`，Content-Type: application/json）**：

| 字段 | 类型 | 必填 | 含义 | 默认/取值 |
|---|---|---|---|---|
| batch_id | number/string | 否 |  |  |
| container_id | number/string | 否 |  |  |
| quantity | number/string | 否 | 报废数量；容器报废可不填（整容器报废） |  |
| reason | string | 是 | 报废原因（必填） |  |
| request_id | number/string | 否 | 幂等ID（可选）。前端/Agent 新调用推荐每次业务操作生成一个 UUID；网络重试必须复用同一个 request_id（同键同参数返回原始结果，同键不同参数返回409）；不传 request_id 时无法保证重试幂等 |  |

**请求示例**：
```json
{
  "batch_id": 1,
  "quantity": 1,
  "reason": "破损报废"
}
```
- **响应 200**：Successful Response（结构 StockChangeResult）
- **响应 422**：Validation Error（结构 HTTPValidationError）

### 库存调整（管理员；原因必填，记录流水）

- **接口名称**：库存调整（管理员；原因必填，记录流水）
- **接口用途**：—
- **方法/路径**：`POST /api/stock/adjust`
- **是否需要登录**：是（鉴权开启时；未开启鉴权的本地演示环境免登录）
- **允许角色**：见“权限”行或接口总览（写操作默认管理员，库存类操作员及以上）

**Body 参数（`StockAdjustCreate`，Content-Type: application/json）**：

| 字段 | 类型 | 必填 | 含义 | 默认/取值 |
|---|---|---|---|---|
| batch_id | number/string | 否 |  |  |
| container_id | number/string | 否 |  |  |
| new_quantity | number/string | 是 | 调整后数量 |  |
| reason | string | 是 | 调整原因（必填） |  |
| request_id | number/string | 否 | 幂等ID（可选）。前端/Agent 新调用推荐每次业务操作生成一个 UUID；网络重试必须复用同一个 request_id（同键同参数返回原始结果，同键不同参数返回409）；不传 request_id 时无法保证重试幂等 |  |

**请求示例**：
```json
{
  "batch_id": 1,
  "new_quantity": 9,
  "reason": "盘点差异调整"
}
```
- **响应 200**：Successful Response（结构 StockChangeResult）
- **响应 422**：Validation Error（结构 HTTPValidationError）

### 整瓶库存迁移为容器明细管理（管理员；可指定每瓶容量与单位）

- **接口名称**：整瓶库存迁移为容器明细管理（管理员；可指定每瓶容量与单位）
- **接口用途**：—
- **方法/路径**：`POST /api/stock/convert-to-containers`
- **是否需要登录**：是（鉴权开启时；未开启鉴权的本地演示环境免登录）
- **允许角色**：见“权限”行或接口总览（写操作默认管理员，库存类操作员及以上）

| 参数 | 位置 | 类型 | 必填 | 说明 |
|---|---|---|---|---|
| batch_id | query | string | 否 | 【兼容旧参数】批次id |
| reason | query | string | 否 | 【兼容旧参数】迁移原因（必填） |
| capacity_per_container | query | string | 否 | 【兼容旧参数】每瓶容量 |
| quantity_unit | query | string（默认 瓶） | 否 | 【兼容旧参数】容量单位 |

**请求示例**：
```json
{
  "batch_id": 1,
  "reason": "整瓶转容器",
  "capacity_per_container": "100",
  "quantity_unit": "mL"
}
```
- **响应 200**：Successful Response
- **响应 422**：Validation Error（结构 HTTPValidationError）

### 维护批次库存下限（管理员）

- **接口名称**：维护批次库存下限（管理员）
- **接口用途**：—
- **方法/路径**：`POST /api/stock/threshold`
- **是否需要登录**：是（鉴权开启时；未开启鉴权的本地演示环境免登录）
- **允许角色**：见“权限”行或接口总览（写操作默认管理员，库存类操作员及以上）

| 参数 | 位置 | 类型 | 必填 | 说明 |
|---|---|---|---|---|
| batch_id | query | integer | 是 | 批次id |
| min_quantity | query | integer | 是 | 库存下限（瓶） |
- **响应 200**：Successful Response
- **响应 422**：Validation Error（结构 HTTPValidationError）

### 出入库流水（append-only，普通接口不可修改删除）

- **接口名称**：出入库流水（append-only，普通接口不可修改删除）
- **接口用途**：—
- **方法/路径**：`GET /api/stock/logs`
- **是否需要登录**：是（鉴权开启时；未开启鉴权的本地演示环境免登录）
- **允许角色**：见“权限”行或接口总览（写操作默认管理员，库存类操作员及以上）

| 参数 | 位置 | 类型 | 必填 | 说明 |
|---|---|---|---|---|
| batch_id | query | integer（默认 0） | 否 | 按批次过滤，0=全部 |
| limit | query | integer（默认 100） | 否 |  |
- **响应 200**：Successful Response
- **响应 422**：Validation Error（结构 HTTPValidationError）


## 容器

### 容器列表

- **接口名称**：容器列表
- **接口用途**：—
- **方法/路径**：`GET /api/containers`
- **是否需要登录**：是（鉴权开启时；未开启鉴权的本地演示环境免登录）
- **允许角色**：见“权限”行或接口总览（写操作默认管理员，库存类操作员及以上）

| 参数 | 位置 | 类型 | 必填 | 说明 |
|---|---|---|---|---|
| batch_id | query | integer（默认 0） | 否 | 按批次过滤，0=全部 |
| status | query | integer（默认 0） | 否 | 0=全部 1未开封 2使用中 3已耗尽 4已报废 5待盘点 |
| keyword | query | string（默认 ） | 否 | 按容器编号/物资名搜索 |
- **响应 200**：Successful Response
- **响应 422**：Validation Error（结构 HTTPValidationError）

### 登记容器（初始数量/单位/位置；bottle 模式批次有库存时需先迁移）

- **接口名称**：登记容器（初始数量/单位/位置；bottle 模式批次有库存时需先迁移）
- **接口用途**：—
- **方法/路径**：`POST /api/containers`
- **是否需要登录**：是（鉴权开启时；未开启鉴权的本地演示环境免登录）
- **允许角色**：见“权限”行或接口总览（写操作默认管理员，库存类操作员及以上）

**Body 参数（`ContainerCreate`，Content-Type: application/json）**：

| 字段 | 类型 | 必填 | 含义 | 默认/取值 |
|---|---|---|---|---|
| batch_id | integer | 是 |  |  |
| container_code | string | 是 |  |  |
| initial_quantity | number/string | 是 | 初始数量 |  |
| quantity_unit | string | 是 | 数量单位，如 mL/g/mg/瓶/MPa |  |
| remaining_quantity | number/string | 否 | 剩余数量，默认等于初始数量 |  |
| status | integer | 否 | 1未开封 2使用中 3已耗尽 4已报废 5待盘点 | 1 |
| quantity_status | number/string | 否 |  | pending_count |
| location | number/string | 否 |  |  |
| low_quantity | number/string | 否 |  |  |
| remark | number/string | 否 |  |  |
| opened_expiry_date | number/string | 否 |  |  |

**请求示例**：
```json
{
  "batch_id": 20,
  "container_code": "C-001",
  "initial_quantity": "100",
  "quantity_unit": "mL",
  "status": 1
}
```
- **响应 201**：Successful Response（结构 ContainerOut）
- **响应 422**：Validation Error（结构 HTTPValidationError）

### 容器详情

- **接口名称**：容器详情
- **接口用途**：—
- **方法/路径**：`GET /api/containers/{container_id}`
- **是否需要登录**：是（鉴权开启时；未开启鉴权的本地演示环境免登录）
- **允许角色**：见“权限”行或接口总览（写操作默认管理员，库存类操作员及以上）

| 参数 | 位置 | 类型 | 必填 | 说明 |
|---|---|---|---|---|
| container_id | path | integer | 是 |  |
- **响应 200**：Successful Response（结构 ContainerOut）
- **响应 422**：Validation Error（结构 HTTPValidationError）

### 开瓶（记录开瓶时间/经手人/开瓶有效期）

- **接口名称**：开瓶（记录开瓶时间/经手人/开瓶有效期）
- **接口用途**：—
- **方法/路径**：`POST /api/containers/{container_id}/open`
- **是否需要登录**：是（鉴权开启时；未开启鉴权的本地演示环境免登录）
- **允许角色**：见“权限”行或接口总览（写操作默认管理员，库存类操作员及以上）

| 参数 | 位置 | 类型 | 必填 | 说明 |
|---|---|---|---|---|
| container_id | path | integer | 是 |  |

**Body 参数（`ContainerOpenCreate`，Content-Type: application/json）**：

| 字段 | 类型 | 必填 | 含义 | 默认/取值 |
|---|---|---|---|---|
| opened_expiry_date | number/string | 否 | 开瓶有效期（人工配置）；缺省按证书/物质配置推算 |  |
| opened_shelf_life_days | number/string | 否 | 开瓶后有效天数（优先于日期） |  |
| location | number/string | 否 |  |  |
| reason | number/string | 否 |  |  |
| request_id | number/string | 否 | 幂等ID（可选）。前端/Agent 新调用推荐每次业务操作生成一个 UUID；网络重试必须复用同一个 request_id（同键同参数返回原始结果，同键不同参数返回409）；不传 request_id 时无法保证重试幂等 |  |

**请求示例**：
```json
{
  "reason": "检定开瓶",
  "opened_shelf_life_days": 30
}
```
- **响应 200**：Successful Response（结构 ContainerOut）
- **响应 422**：Validation Error（结构 HTTPValidationError）

### 一次性使用物质容器使用结束（剩余量报废/待处置，与实验消耗分开记录）

- **接口名称**：一次性使用物质容器使用结束（剩余量报废/待处置，与实验消耗分开记录）
- **接口用途**：—
- **方法/路径**：`POST /api/containers/{container_id}/finish`
- **是否需要登录**：是（鉴权开启时；未开启鉴权的本地演示环境免登录）
- **允许角色**：见“权限”行或接口总览（写操作默认管理员，库存类操作员及以上）

| 参数 | 位置 | 类型 | 必填 | 说明 |
|---|---|---|---|---|
| container_id | path | integer | 是 |  |
| reason | query | string（默认 ） | 否 | 结束/报废原因 |
| request_id | query | string | 否 | 幂等ID |
- **响应 200**：Successful Response
- **响应 422**：Validation Error（结构 HTTPValidationError）


## 证书档案

### 证书档案列表（F7；支持编号/批次/名称/状态筛选）

- **接口名称**：证书档案列表（F7；支持编号/批次/名称/状态筛选）
- **接口用途**：—
- **方法/路径**：`GET /api/certificates`
- **是否需要登录**：是（鉴权开启时；未开启鉴权的本地演示环境免登录）
- **允许角色**：见“权限”行或接口总览（写操作默认管理员，库存类操作员及以上）

| 参数 | 位置 | 类型 | 必填 | 说明 |
|---|---|---|---|---|
| batch_id | query | integer（默认 0） | 否 | 按批次过滤，0=全部 |
| keyword | query | string（默认 ） | 否 | 按编号/名称/文件名搜索 |
| verification_status | query | string（默认 ） | 否 | 按核验状态过滤 |
| limit | query | integer（默认 200） | 否 |  |
| offset | query | integer（默认 0） | 否 |  |
- **响应 200**：Successful Response
- **响应 422**：Validation Error（结构 HTTPValidationError）

### 上传证书 PDF（按实际内容校验格式/大小/SHA256 重复）

- **接口名称**：上传证书 PDF（按实际内容校验格式/大小/SHA256 重复）
- **接口用途**：—
- **方法/路径**：`POST /api/certificates/upload`
- **是否需要登录**：是（鉴权开启时；未开启鉴权的本地演示环境免登录）
- **允许角色**：见“权限”行或接口总览（写操作默认管理员，库存类操作员及以上）

**Body 参数（`Body_upload_certificate_api_certificates_upload_post`，Content-Type: multipart/form-data）**：

| 字段 | 类型 | 必填 | 含义 | 默认/取值 |
|---|---|---|---|---|
| file | string | 是 |  |  |
- **响应 200**：Successful Response
- **响应 422**：Validation Error（结构 HTTPValidationError）

### 证书详情

- **接口名称**：证书详情
- **接口用途**：—
- **方法/路径**：`GET /api/certificates/{certificate_id}`
- **是否需要登录**：是（鉴权开启时；未开启鉴权的本地演示环境免登录）
- **允许角色**：见“权限”行或接口总览（写操作默认管理员，库存类操作员及以上）

| 参数 | 位置 | 类型 | 必填 | 说明 |
|---|---|---|---|---|
| certificate_id | path | integer | 是 |  |
- **响应 200**：Successful Response
- **响应 422**：Validation Error（结构 HTTPValidationError）

### 证书原件下载（受控接口，自动兼容历史异常扩展名路径）

- **接口名称**：证书原件下载（受控接口，自动兼容历史异常扩展名路径）
- **接口用途**：—
- **方法/路径**：`GET /api/certificates/{certificate_id}/file`
- **是否需要登录**：是（鉴权开启时；未开启鉴权的本地演示环境免登录）
- **允许角色**：见“权限”行或接口总览（写操作默认管理员，库存类操作员及以上）

| 参数 | 位置 | 类型 | 必填 | 说明 |
|---|---|---|---|---|
| certificate_id | path | integer | 是 |  |
- **响应 200**：Successful Response
- **响应 422**：Validation Error（结构 HTTPValidationError）

### Agent 提交识别结果（草稿，等待人工确认）

- **接口名称**：Agent 提交识别结果（草稿，等待人工确认）
- **接口用途**：—
- **方法/路径**：`POST /api/certificates/{certificate_id}/extraction`
- **是否需要登录**：是（鉴权开启时；未开启鉴权的本地演示环境免登录）
- **允许角色**：见“权限”行或接口总览（写操作默认管理员，库存类操作员及以上）

| 参数 | 位置 | 类型 | 必填 | 说明 |
|---|---|---|---|---|
| certificate_id | path | integer | 是 |  |

**Body 参数（`ExtractionSubmit`，Content-Type: application/json）**：

| 字段 | 类型 | 必填 | 含义 | 默认/取值 |
|---|---|---|---|---|
| material | object(任意键值) | 是 | 物质信息：code/name/name_en/cas_no/category/producer 等 |  |
| batch | object(任意键值) | 是 | 批次信息：batch_no/certification_date/expiry_date |  |
| certificate | object(任意键值) | 否 | 证书信息：cert_version/issued_by/issued_date |  |
| values | array | 是 | 定值记录列表：[{component,standard_value,value_unit,uncertainty,...}] |  |
| meta | object(任意键值) | 否 | 附加信息：pack_spec/storage_condition/usage_note 等 |  |

**请求示例**：
```json
{
  "material": {
    "code": "GBW(E) 130406",
    "name": "甲醇中胆固醇溶液标准物质",
    "producer": "中国计量科学研究院",
    "category": "国家二级"
  },
  "batch": {
    "batch_no": "250630",
    "certification_date": "2025-06-30",
    "expiry_date": "2027-06-29"
  },
  "certificate": {
    "cert_version": "2.0"
  },
  "values": [
    {
      "standard_value": "5.00",
      "value_unit": "µg/mL",
      "uncertainty": "5",
      "coverage_factor": "k=2"
    }
  ],
  "meta": {
    "pack_spec": "2mL/瓶",
    "storage_condition": "冷藏、避光"
  }
}
```
- **响应 200**：Successful Response
- **响应 422**：Validation Error（结构 HTTPValidationError）

### 人工确认建档（管理员；建立物质/批次/定值/证书关联）

- **接口名称**：人工确认建档（管理员；建立物质/批次/定值/证书关联）
- **接口用途**：—
- **方法/路径**：`POST /api/certificates/{certificate_id}/confirm`
- **是否需要登录**：是（鉴权开启时；未开启鉴权的本地演示环境免登录）
- **允许角色**：见“权限”行或接口总览（写操作默认管理员，库存类操作员及以上）

| 参数 | 位置 | 类型 | 必填 | 说明 |
|---|---|---|---|---|
| certificate_id | path | integer | 是 |  |
- **响应 200**：Successful Response
- **响应 422**：Validation Error（结构 HTTPValidationError）

### 驳回识别结果（管理员）

- **接口名称**：驳回识别结果（管理员）
- **接口用途**：—
- **方法/路径**：`POST /api/certificates/{certificate_id}/reject`
- **是否需要登录**：是（鉴权开启时；未开启鉴权的本地演示环境免登录）
- **允许角色**：见“权限”行或接口总览（写操作默认管理员，库存类操作员及以上）

| 参数 | 位置 | 类型 | 必填 | 说明 |
|---|---|---|---|---|
| certificate_id | path | integer | 是 |  |
| reason | query | string | 是 |  |
- **响应 200**：Successful Response
- **响应 422**：Validation Error（结构 HTTPValidationError）

### 证书历史（识别/确认/驳回留痕）

- **接口名称**：证书历史（识别/确认/驳回留痕）
- **接口用途**：—
- **方法/路径**：`GET /api/certificates/{certificate_id}/history`
- **是否需要登录**：是（鉴权开启时；未开启鉴权的本地演示环境免登录）
- **允许角色**：见“权限”行或接口总览（写操作默认管理员，库存类操作员及以上）

| 参数 | 位置 | 类型 | 必填 | 说明 |
|---|---|---|---|---|
| certificate_id | path | integer | 是 |  |
- **响应 200**：Successful Response
- **响应 422**：Validation Error（结构 HTTPValidationError）

### 证书历史版本（同批次全部证书版本）

- **接口名称**：证书历史版本（同批次全部证书版本）
- **接口用途**：—
- **方法/路径**：`GET /api/certificates/{certificate_id}/versions`
- **是否需要登录**：是（鉴权开启时；未开启鉴权的本地演示环境免登录）
- **允许角色**：见“权限”行或接口总览（写操作默认管理员，库存类操作员及以上）

| 参数 | 位置 | 类型 | 必填 | 说明 |
|---|---|---|---|---|
| certificate_id | path | integer | 是 |  |
- **响应 200**：Successful Response
- **响应 422**：Validation Error（结构 HTTPValidationError）

### 证书附件完整性检查（存在/大小/SHA256/PDF文件头）

- **接口名称**：证书附件完整性检查（存在/大小/SHA256/PDF文件头）
- **接口用途**：—
- **方法/路径**：`GET /api/certificates/{certificate_id}/integrity`
- **是否需要登录**：是（鉴权开启时；未开启鉴权的本地演示环境免登录）
- **允许角色**：见“权限”行或接口总览（写操作默认管理员，库存类操作员及以上）

| 参数 | 位置 | 类型 | 必填 | 说明 |
|---|---|---|---|---|
| certificate_id | path | integer | 是 |  |
- **响应 200**：Successful Response
- **响应 422**：Validation Error（结构 HTTPValidationError）


## 检定项目

### 检定项目列表

- **接口名称**：检定项目列表
- **接口用途**：—
- **方法/路径**：`GET /api/projects`
- **是否需要登录**：是（鉴权开启时；未开启鉴权的本地演示环境免登录）
- **允许角色**：见“权限”行或接口总览（写操作默认管理员，库存类操作员及以上）
- **响应 200**：Successful Response

### 新增检定项目

- **接口名称**：新增检定项目
- **接口用途**：—
- **方法/路径**：`POST /api/projects`
- **是否需要登录**：是（鉴权开启时；未开启鉴权的本地演示环境免登录）
- **允许角色**：见“权限”行或接口总览（写操作默认管理员，库存类操作员及以上）

**Body 参数（`ProjectCreate`，Content-Type: application/json）**：

| 字段 | 类型 | 必填 | 含义 | 默认/取值 |
|---|---|---|---|---|
| code | number/string | 否 | 项目编号/规程代码 |  |
| name | string | 是 |  |  |
| category | number/string | 否 |  |  |
| description | number/string | 否 |  |  |
| standard_code | number/string | 否 |  |  |
| verification_status | number/string | 否 |  | pending |
| data_source | number/string | 否 |  |  |
| remark | number/string | 否 |  |  |

**请求示例**：
```json
{
  "code": "JJG 700-2016",
  "name": "气相色谱仪检定",
  "verification_status": "verified"
}
```
- **响应 201**：Successful Response（结构 ProjectOut）
- **响应 422**：Validation Error（结构 HTTPValidationError）

### 项目详情

- **接口名称**：项目详情
- **接口用途**：—
- **方法/路径**：`GET /api/projects/{project_id}`
- **是否需要登录**：是（鉴权开启时；未开启鉴权的本地演示环境免登录）
- **允许角色**：见“权限”行或接口总览（写操作默认管理员，库存类操作员及以上）

| 参数 | 位置 | 类型 | 必填 | 说明 |
|---|---|---|---|---|
| project_id | path | integer | 是 |  |
- **响应 200**：Successful Response（结构 ProjectOut）
- **响应 422**：Validation Error（结构 HTTPValidationError）

### 编辑项目

- **接口名称**：编辑项目
- **接口用途**：—
- **方法/路径**：`PUT /api/projects/{project_id}`
- **是否需要登录**：是（鉴权开启时；未开启鉴权的本地演示环境免登录）
- **允许角色**：见“权限”行或接口总览（写操作默认管理员，库存类操作员及以上）

| 参数 | 位置 | 类型 | 必填 | 说明 |
|---|---|---|---|---|
| project_id | path | integer | 是 |  |

**Body 参数（`ProjectUpdate`，Content-Type: application/json）**：

| 字段 | 类型 | 必填 | 含义 | 默认/取值 |
|---|---|---|---|---|
| code | number/string | 否 |  |  |
| name | number/string | 否 |  |  |
| category | number/string | 否 |  |  |
| description | number/string | 否 |  |  |
| standard_code | number/string | 否 |  |  |
| verification_status | number/string | 否 |  |  |
| data_source | number/string | 否 |  |  |
| remark | number/string | 否 |  |  |
- **响应 200**：Successful Response（结构 ProjectOut）
- **响应 422**：Validation Error（结构 HTTPValidationError）

### 删除项目（仅限无关联的）

- **接口名称**：删除项目（仅限无关联的）
- **接口用途**：—
- **方法/路径**：`DELETE /api/projects/{project_id}`
- **是否需要登录**：是（鉴权开启时；未开启鉴权的本地演示环境免登录）
- **允许角色**：见“权限”行或接口总览（写操作默认管理员，库存类操作员及以上）

| 参数 | 位置 | 类型 | 必填 | 说明 |
|---|---|---|---|---|
| project_id | path | integer | 是 |  |
- **响应 200**：Successful Response
- **响应 422**：Validation Error（结构 HTTPValidationError）

### 停用项目

- **接口名称**：停用项目
- **接口用途**：—
- **方法/路径**：`POST /api/projects/{project_id}/disable`
- **是否需要登录**：是（鉴权开启时；未开启鉴权的本地演示环境免登录）
- **允许角色**：见“权限”行或接口总览（写操作默认管理员，库存类操作员及以上）

| 参数 | 位置 | 类型 | 必填 | 说明 |
|---|---|---|---|---|
| project_id | path | integer | 是 |  |
- **响应 200**：Successful Response（结构 ProjectOut）
- **响应 422**：Validation Error（结构 HTTPValidationError）

### 启用项目

- **接口名称**：启用项目
- **接口用途**：—
- **方法/路径**：`POST /api/projects/{project_id}/enable`
- **是否需要登录**：是（鉴权开启时；未开启鉴权的本地演示环境免登录）
- **允许角色**：见“权限”行或接口总览（写操作默认管理员，库存类操作员及以上）

| 参数 | 位置 | 类型 | 必填 | 说明 |
|---|---|---|---|---|
| project_id | path | integer | 是 |  |
- **响应 200**：Successful Response（结构 ProjectOut）
- **响应 422**：Validation Error（结构 HTTPValidationError）

### 项目所需标准物质

- **接口名称**：项目所需标准物质
- **接口用途**：—
- **方法/路径**：`GET /api/projects/{project_id}/materials`
- **是否需要登录**：是（鉴权开启时；未开启鉴权的本地演示环境免登录）
- **允许角色**：见“权限”行或接口总览（写操作默认管理员，库存类操作员及以上）

| 参数 | 位置 | 类型 | 必填 | 说明 |
|---|---|---|---|---|
| project_id | path | integer | 是 |  |
- **响应 200**：Successful Response
- **响应 422**：Validation Error（结构 HTTPValidationError）

### 关联标准物质（必需/可选、预计用量、浓度要求、依据）

- **接口名称**：关联标准物质（必需/可选、预计用量、浓度要求、依据）
- **接口用途**：—
- **方法/路径**：`POST /api/projects/{project_id}/materials`
- **是否需要登录**：是（鉴权开启时；未开启鉴权的本地演示环境免登录）
- **允许角色**：见“权限”行或接口总览（写操作默认管理员，库存类操作员及以上）

| 参数 | 位置 | 类型 | 必填 | 说明 |
|---|---|---|---|---|
| project_id | path | integer | 是 |  |

**Body 参数（`ProjectMaterialLink`，Content-Type: application/json）**：

| 字段 | 类型 | 必填 | 含义 | 默认/取值 |
|---|---|---|---|---|
| material_id | integer | 是 |  |  |
| requirement_type | string | 否 | required必需/optional可选 | required |
| expected_usage | number/string | 否 |  |  |
| usage_unit | number/string | 否 |  |  |
| concentration_requirement | number/string | 否 |  |  |
| usage_note | number/string | 否 |  |  |
| basis | number/string | 否 | 关联依据（证书编号等） |  |
| verification_status | number/string | 否 |  | pending |

**请求示例**：
```json
{
  "material_id": 1,
  "requirement_type": "required",
  "expected_usage": "1",
  "usage_unit": "瓶",
  "verification_status": "confirmed"
}
```
- **响应 200**：Successful Response
- **响应 422**：Validation Error（结构 HTTPValidationError）

### 维护项目-物质配置（预计用量/浓度要求/依据/适用条件）

- **接口名称**：维护项目-物质配置（预计用量/浓度要求/依据/适用条件）
- **接口用途**：—
- **方法/路径**：`PUT /api/projects/{project_id}/materials/{material_id}`
- **是否需要登录**：是（鉴权开启时；未开启鉴权的本地演示环境免登录）
- **允许角色**：见“权限”行或接口总览（写操作默认管理员，库存类操作员及以上）

| 参数 | 位置 | 类型 | 必填 | 说明 |
|---|---|---|---|---|
| project_id | path | integer | 是 |  |
| material_id | path | integer | 是 |  |

**Body 参数（`ProjectMaterialLink`，Content-Type: application/json）**：

| 字段 | 类型 | 必填 | 含义 | 默认/取值 |
|---|---|---|---|---|
| material_id | integer | 是 |  |  |
| requirement_type | string | 否 | required必需/optional可选 | required |
| expected_usage | number/string | 否 |  |  |
| usage_unit | number/string | 否 |  |  |
| concentration_requirement | number/string | 否 |  |  |
| usage_note | number/string | 否 |  |  |
| basis | number/string | 否 | 关联依据（证书编号等） |  |
| verification_status | number/string | 否 |  | pending |
- **响应 200**：Successful Response
- **响应 422**：Validation Error（结构 HTTPValidationError）

### 解除项目-物质关联

- **接口名称**：解除项目-物质关联
- **接口用途**：—
- **方法/路径**：`DELETE /api/projects/{project_id}/materials/{material_id}`
- **是否需要登录**：是（鉴权开启时；未开启鉴权的本地演示环境免登录）
- **允许角色**：见“权限”行或接口总览（写操作默认管理员，库存类操作员及以上）

| 参数 | 位置 | 类型 | 必填 | 说明 |
|---|---|---|---|---|
| project_id | path | integer | 是 |  |
| material_id | path | integer | 是 |  |
- **响应 200**：Successful Response
- **响应 422**：Validation Error（结构 HTTPValidationError）

### 项目所需设备

- **接口名称**：项目所需设备
- **接口用途**：—
- **方法/路径**：`GET /api/projects/{project_id}/devices`
- **是否需要登录**：是（鉴权开启时；未开启鉴权的本地演示环境免登录）
- **允许角色**：见“权限”行或接口总览（写操作默认管理员，库存类操作员及以上）

| 参数 | 位置 | 类型 | 必填 | 说明 |
|---|---|---|---|---|
| project_id | path | integer | 是 |  |
- **响应 200**：Successful Response
- **响应 422**：Validation Error（结构 HTTPValidationError）

### 关联设备（主标准/配套，必需或可选）

- **接口名称**：关联设备（主标准/配套，必需或可选）
- **接口用途**：—
- **方法/路径**：`POST /api/projects/{project_id}/devices`
- **是否需要登录**：是（鉴权开启时；未开启鉴权的本地演示环境免登录）
- **允许角色**：见“权限”行或接口总览（写操作默认管理员，库存类操作员及以上）

| 参数 | 位置 | 类型 | 必填 | 说明 |
|---|---|---|---|---|
| project_id | path | integer | 是 |  |

**Body 参数（`ProjectDeviceLink`，Content-Type: application/json）**：

| 字段 | 类型 | 必填 | 含义 | 默认/取值 |
|---|---|---|---|---|
| device_id | integer | 是 |  |  |
| relation_role | string | 否 | measurement_standard/supporting | supporting |
| requirement_type | string | 否 | required/optional | required |
| usage_note | number/string | 否 |  |  |
| basis | number/string | 否 |  |  |
| verification_status | number/string | 否 |  | pending |

**请求示例**：
```json
{
  "device_id": 1,
  "relation_role": "measurement_standard",
  "requirement_type": "required",
  "verification_status": "confirmed"
}
```
- **响应 200**：Successful Response
- **响应 422**：Validation Error（结构 HTTPValidationError）

### 解除项目-设备关联

- **接口名称**：解除项目-设备关联
- **接口用途**：—
- **方法/路径**：`DELETE /api/projects/{project_id}/devices/{device_id}`
- **是否需要登录**：是（鉴权开启时；未开启鉴权的本地演示环境免登录）
- **允许角色**：见“权限”行或接口总览（写操作默认管理员，库存类操作员及以上）

| 参数 | 位置 | 类型 | 必填 | 说明 |
|---|---|---|---|---|
| project_id | path | integer | 是 |  |
| device_id | path | integer | 是 |  |
- **响应 200**：Successful Response
- **响应 422**：Validation Error（结构 HTTPValidationError）

### 项目任务一查：物质+批次+推荐+设备+能否开展

- **接口名称**：项目任务一查：物质+批次+推荐+设备+能否开展
- **接口用途**：—
- **方法/路径**：`GET /api/projects/{project_id}/task-brief`
- **是否需要登录**：是（鉴权开启时；未开启鉴权的本地演示环境免登录）
- **允许角色**：见“权限”行或接口总览（写操作默认管理员，库存类操作员及以上）

| 参数 | 位置 | 类型 | 必填 | 说明 |
|---|---|---|---|---|
| project_id | path | integer | 是 |  |
| planned_date | query | string | 否 | 计划使用日期，默认今天 |
| task_quantity | query | integer（默认 1） | 否 | 任务数量 |
- **响应 200**：Successful Response（结构 ProjectTaskBrief）
- **响应 422**：Validation Error（结构 HTTPValidationError）


## 仪器

### 仪器列表

- **接口名称**：仪器列表
- **接口用途**：—
- **方法/路径**：`GET /api/devices`
- **是否需要登录**：是（鉴权开启时；未开启鉴权的本地演示环境免登录）
- **允许角色**：见“权限”行或接口总览（写操作默认管理员，库存类操作员及以上）
- **响应 200**：Successful Response

### 新增仪器/检定装置

- **接口名称**：新增仪器/检定装置
- **接口用途**：—
- **方法/路径**：`POST /api/devices`
- **是否需要登录**：是（鉴权开启时；未开启鉴权的本地演示环境免登录）
- **允许角色**：见“权限”行或接口总览（写操作默认管理员，库存类操作员及以上）

**Body 参数（`DeviceCreate`，Content-Type: application/json）**：

| 字段 | 类型 | 必填 | 含义 | 默认/取值 |
|---|---|---|---|---|
| name | string | 是 |  |  |
| device_type | number/string | 否 | measurement_standard/supporting | measurement_standard |
| asset_no | number/string | 否 |  |  |
| metrology_code | number/string | 否 |  |  |
| model | number/string | 否 |  |  |
| manufacturer | number/string | 否 |  |  |
| serial_no | number/string | 否 |  |  |
| owner_unit | number/string | 否 |  |  |
| location | number/string | 否 |  |  |
| manager | number/string | 否 |  |  |
| verify_range | number/string | 否 |  |  |
| uncertainty | number/string | 否 |  |  |
| cert_no | number/string | 否 |  |  |
| cert_valid_from | number/string | 否 |  |  |
| cert_valid_to | number/string | 否 |  |  |
| verification_cycle_months | number/string | 否 |  |  |
| last_verification_date | number/string | 否 |  |  |
| next_verification_date | number/string | 否 |  |  |
| verification_status | number/string | 否 |  | pending |
| data_source | number/string | 否 |  |  |
| remark | number/string | 否 |  |  |

**请求示例**：
```json
{
  "name": "气相色谱仪检定装置",
  "device_type": "measurement_standard",
  "metrology_code": "46116907"
}
```
- **响应 201**：Successful Response（结构 DeviceOut）
- **响应 422**：Validation Error（结构 HTTPValidationError）

### 编辑仪器（只改提交的字段）

- **接口名称**：编辑仪器（只改提交的字段）
- **接口用途**：—
- **方法/路径**：`PUT /api/devices/{device_id}`
- **是否需要登录**：是（鉴权开启时；未开启鉴权的本地演示环境免登录）
- **允许角色**：见“权限”行或接口总览（写操作默认管理员，库存类操作员及以上）

| 参数 | 位置 | 类型 | 必填 | 说明 |
|---|---|---|---|---|
| device_id | path | integer | 是 |  |

**Body 参数（`DeviceUpdate`，Content-Type: application/json）**：

| 字段 | 类型 | 必填 | 含义 | 默认/取值 |
|---|---|---|---|---|
| name | number/string | 否 |  |  |
| device_type | number/string | 否 |  |  |
| asset_no | number/string | 否 |  |  |
| metrology_code | number/string | 否 |  |  |
| model | number/string | 否 |  |  |
| manufacturer | number/string | 否 |  |  |
| serial_no | number/string | 否 |  |  |
| owner_unit | number/string | 否 |  |  |
| location | number/string | 否 |  |  |
| manager | number/string | 否 |  |  |
| verify_range | number/string | 否 |  |  |
| uncertainty | number/string | 否 |  |  |
| cert_no | number/string | 否 |  |  |
| cert_valid_from | number/string | 否 |  |  |
| cert_valid_to | number/string | 否 |  |  |
| verification_cycle_months | number/string | 否 |  |  |
| last_verification_date | number/string | 否 |  |  |
| next_verification_date | number/string | 否 |  |  |
| verification_status | number/string | 否 |  |  |
| data_source | number/string | 否 |  |  |
| remark | number/string | 否 |  |  |
- **响应 200**：Successful Response（结构 DeviceOut）
- **响应 422**：Validation Error（结构 HTTPValidationError）

### 仪器详情

- **接口名称**：仪器详情
- **接口用途**：—
- **方法/路径**：`GET /api/devices/{device_id}`
- **是否需要登录**：是（鉴权开启时；未开启鉴权的本地演示环境免登录）
- **允许角色**：见“权限”行或接口总览（写操作默认管理员，库存类操作员及以上）

| 参数 | 位置 | 类型 | 必填 | 说明 |
|---|---|---|---|---|
| device_id | path | integer | 是 |  |
- **响应 200**：Successful Response（结构 DeviceOut）
- **响应 422**：Validation Error（结构 HTTPValidationError）

### 停用仪器

- **接口名称**：停用仪器
- **接口用途**：—
- **方法/路径**：`POST /api/devices/{device_id}/disable`
- **是否需要登录**：是（鉴权开启时；未开启鉴权的本地演示环境免登录）
- **允许角色**：见“权限”行或接口总览（写操作默认管理员，库存类操作员及以上）

| 参数 | 位置 | 类型 | 必填 | 说明 |
|---|---|---|---|---|
| device_id | path | integer | 是 |  |
- **响应 200**：Successful Response（结构 DeviceOut）
- **响应 422**：Validation Error（结构 HTTPValidationError）

### 启用仪器

- **接口名称**：启用仪器
- **接口用途**：—
- **方法/路径**：`POST /api/devices/{device_id}/enable`
- **是否需要登录**：是（鉴权开启时；未开启鉴权的本地演示环境免登录）
- **允许角色**：见“权限”行或接口总览（写操作默认管理员，库存类操作员及以上）

| 参数 | 位置 | 类型 | 必填 | 说明 |
|---|---|---|---|---|
| device_id | path | integer | 是 |  |
- **响应 200**：Successful Response（结构 DeviceOut）
- **响应 422**：Validation Error（结构 HTTPValidationError）

### 仪器配套的标准物质

- **接口名称**：仪器配套的标准物质
- **接口用途**：—
- **方法/路径**：`GET /api/devices/{device_id}/materials`
- **是否需要登录**：是（鉴权开启时；未开启鉴权的本地演示环境免登录）
- **允许角色**：见“权限”行或接口总览（写操作默认管理员，库存类操作员及以上）

| 参数 | 位置 | 类型 | 必填 | 说明 |
|---|---|---|---|---|
| device_id | path | integer | 是 |  |
- **响应 200**：Successful Response
- **响应 422**：Validation Error（结构 HTTPValidationError）

### 检定任务一查：物资+库存+推荐批次+设备状态（兼容并完善）

- **接口名称**：检定任务一查：物资+库存+推荐批次+设备状态（兼容并完善）
- **接口用途**：—
- **方法/路径**：`GET /api/devices/{device_id}/task-brief`
- **是否需要登录**：是（鉴权开启时；未开启鉴权的本地演示环境免登录）
- **允许角色**：见“权限”行或接口总览（写操作默认管理员，库存类操作员及以上）

| 参数 | 位置 | 类型 | 必填 | 说明 |
|---|---|---|---|---|
| device_id | path | integer | 是 |  |
| planned_date | query | string | 否 | 计划使用日期，默认今天 |
| task_quantity | query | integer（默认 1） | 否 |  |
- **响应 200**：Successful Response（结构 DeviceTaskBrief）
- **响应 422**：Validation Error（结构 HTTPValidationError）

### 设备证书档案（考核/检定/校准，含历史）

- **接口名称**：设备证书档案（考核/检定/校准，含历史）
- **接口用途**：—
- **方法/路径**：`GET /api/devices/{device_id}/certificates`
- **是否需要登录**：是（鉴权开启时；未开启鉴权的本地演示环境免登录）
- **允许角色**：见“权限”行或接口总览（写操作默认管理员，库存类操作员及以上）

| 参数 | 位置 | 类型 | 必填 | 说明 |
|---|---|---|---|---|
| device_id | path | integer | 是 |  |
- **响应 200**：Successful Response
- **响应 422**：Validation Error（结构 HTTPValidationError）

### 上传设备证书（考核/检定/校准）

- **接口名称**：上传设备证书（考核/检定/校准）
- **接口用途**：—
- **方法/路径**：`POST /api/devices/{device_id}/certificates/upload`
- **是否需要登录**：是（鉴权开启时；未开启鉴权的本地演示环境免登录）
- **允许角色**：见“权限”行或接口总览（写操作默认管理员，库存类操作员及以上）

| 参数 | 位置 | 类型 | 必填 | 说明 |
|---|---|---|---|---|
| device_id | path | integer | 是 |  |
| cert_type | query | string（默认 assessment） | 否 | assessment考核/verification检定/calibration校准 |
| cert_no | query | string | 否 |  |
| valid_from | query | string | 否 |  |
| valid_to | query | string | 否 |  |
| is_current | query | integer（默认 1） | 否 | 1=当前版本 0=历史版本 |

**Body 参数（`Body_upload_device_certificate_api_devices__device_id__certificates_upload_post`，Content-Type: multipart/form-data）**：

| 字段 | 类型 | 必填 | 含义 | 默认/取值 |
|---|---|---|---|---|
| file | string | 是 |  |  |
- **响应 200**：Successful Response
- **响应 422**：Validation Error（结构 HTTPValidationError）

### 设备证书原件下载

- **接口名称**：设备证书原件下载
- **接口用途**：—
- **方法/路径**：`GET /api/devices/{device_id}/certificates/{cert_id}/file`
- **是否需要登录**：是（鉴权开启时；未开启鉴权的本地演示环境免登录）
- **允许角色**：见“权限”行或接口总览（写操作默认管理员，库存类操作员及以上）

| 参数 | 位置 | 类型 | 必填 | 说明 |
|---|---|---|---|---|
| device_id | path | integer | 是 |  |
| cert_id | path | integer | 是 |  |
- **响应 200**：Successful Response
- **响应 422**：Validation Error（结构 HTTPValidationError）


## 预警

### 批次效期预警（默认90天内到期，含已过期）

- **接口名称**：批次效期预警（默认90天内到期，含已过期）
- **接口用途**：—
- **方法/路径**：`GET /api/alerts/expiry`
- **是否需要登录**：是（鉴权开启时；未开启鉴权的本地演示环境免登录）
- **允许角色**：见“权限”行或接口总览（写操作默认管理员，库存类操作员及以上）

| 参数 | 位置 | 类型 | 必填 | 说明 |
|---|---|---|---|---|
| days | query | integer（默认 90） | 否 | 预警窗口天数 |
- **响应 200**：Successful Response
- **响应 422**：Validation Error（结构 HTTPValidationError）

### 库存下限预警（仅已盘点确认的有效库存参与；待盘点不误报）

- **接口名称**：库存下限预警（仅已盘点确认的有效库存参与；待盘点不误报）
- **接口用途**：—
- **方法/路径**：`GET /api/alerts/stock`
- **是否需要登录**：是（鉴权开启时；未开启鉴权的本地演示环境免登录）
- **允许角色**：见“权限”行或接口总览（写操作默认管理员，库存类操作员及以上）
- **响应 200**：Successful Response

### 仪器考核证书效期预警（考核证书不等于校准有效期）

- **接口名称**：仪器考核证书效期预警（考核证书不等于校准有效期）
- **接口用途**：—
- **方法/路径**：`GET /api/alerts/device-cert`
- **是否需要登录**：是（鉴权开启时；未开启鉴权的本地演示环境免登录）
- **允许角色**：见“权限”行或接口总览（写操作默认管理员，库存类操作员及以上）

| 参数 | 位置 | 类型 | 必填 | 说明 |
|---|---|---|---|---|
| days | query | integer（默认 90） | 否 | 预警窗口天数 |
- **响应 200**：Successful Response
- **响应 422**：Validation Error（结构 HTTPValidationError）

### 预警事件列表（去重/生命周期）

- **接口名称**：预警事件列表（去重/生命周期）
- **接口用途**：—
- **方法/路径**：`GET /api/alerts`
- **是否需要登录**：是（鉴权开启时；未开启鉴权的本地演示环境免登录）
- **允许角色**：见“权限”行或接口总览（写操作默认管理员，库存类操作员及以上）

| 参数 | 位置 | 类型 | 必填 | 说明 |
|---|---|---|---|---|
| status | query | string（默认 open） | 否 | open/resolved/all |
| alert_type | query | string（默认 ） | 否 | 按类型过滤 |
| severity | query | string（默认 ） | 否 | info/warning/critical |
| limit | query | integer（默认 200） | 否 |  |
- **响应 200**：Successful Response
- **响应 422**：Validation Error（结构 HTTPValidationError）

### 预警统一汇总（按类型/级别计数 + 打开数量）

- **接口名称**：预警统一汇总（按类型/级别计数 + 打开数量）
- **接口用途**：—
- **方法/路径**：`GET /api/alerts/summary`
- **是否需要登录**：是（鉴权开启时；未开启鉴权的本地演示环境免登录）
- **允许角色**：见“权限”行或接口总览（写操作默认管理员，库存类操作员及以上）
- **响应 200**：Successful Response

### 预警总览（给前端/Agent 直接展示的聚合视图）

- **接口名称**：预警总览（给前端/Agent 直接展示的聚合视图）
- **接口用途**：—
- **方法/路径**：`GET /api/alerts/overview`
- **是否需要登录**：是（鉴权开启时；未开启鉴权的本地演示环境免登录）
- **允许角色**：见“权限”行或接口总览（写操作默认管理员，库存类操作员及以上）
- **响应 200**：Successful Response

### 手动触发一次预警检查（管理员）

- **接口名称**：手动触发一次预警检查（管理员）
- **接口用途**：—
- **方法/路径**：`POST /api/alerts/run`
- **是否需要登录**：是（鉴权开启时；未开启鉴权的本地演示环境免登录）
- **允许角色**：见“权限”行或接口总览（写操作默认管理员，库存类操作员及以上）
- **响应 200**：Successful Response

### 标记已读

- **接口名称**：标记已读
- **接口用途**：—
- **方法/路径**：`POST /api/alerts/{alert_id}/ack`
- **是否需要登录**：是（鉴权开启时；未开启鉴权的本地演示环境免登录）
- **允许角色**：见“权限”行或接口总览（写操作默认管理员，库存类操作员及以上）

| 参数 | 位置 | 类型 | 必填 | 说明 |
|---|---|---|---|---|
| alert_id | path | integer | 是 |  |
- **响应 200**：Successful Response
- **响应 422**：Validation Error（结构 HTTPValidationError）

### 标记已处理并解除（管理员）

- **接口名称**：标记已处理并解除（管理员）
- **接口用途**：—
- **方法/路径**：`POST /api/alerts/{alert_id}/resolve`
- **是否需要登录**：是（鉴权开启时；未开启鉴权的本地演示环境免登录）
- **允许角色**：见“权限”行或接口总览（写操作默认管理员，库存类操作员及以上）

| 参数 | 位置 | 类型 | 必填 | 说明 |
|---|---|---|---|---|
| alert_id | path | integer | 是 |  |
- **响应 200**：Successful Response
- **响应 422**：Validation Error（结构 HTTPValidationError）

### 读取预警配置

- **接口名称**：读取预警配置
- **接口用途**：—
- **方法/路径**：`GET /api/alerts/config`
- **是否需要登录**：是（鉴权开启时；未开启鉴权的本地演示环境免登录）
- **允许角色**：见“权限”行或接口总览（写操作默认管理员，库存类操作员及以上）
- **响应 200**：Successful Response

### 更新预警配置（管理员：预警天数/设备证书窗口/断供窗口）

- **接口名称**：更新预警配置（管理员：预警天数/设备证书窗口/断供窗口）
- **接口用途**：—
- **方法/路径**：`PUT /api/alerts/config`
- **是否需要登录**：是（鉴权开启时；未开启鉴权的本地演示环境免登录）
- **允许角色**：见“权限”行或接口总览（写操作默认管理员，库存类操作员及以上）

**Body 参数（`AlertConfigBody`，Content-Type: application/json）**：

| 字段 | 类型 | 必填 | 含义 | 默认/取值 |
|---|---|---|---|---|
| expiry_warning_days | array | 否 |  | [7, 30, 60, 90] |
| default_days | integer | 否 |  | 90 |
| device_cert_days | integer | 否 |  | 90 |
| projected_stock_days | integer | 否 |  | 30 |
- **响应 200**：Successful Response
- **响应 422**：Validation Error（结构 HTTPValidationError）


## 采购建议

### 采购量建议（按物质逐条给出算法过程，可解释）

- **接口名称**：采购量建议（按物质逐条给出算法过程，可解释）
- **接口用途**：—
- **方法/路径**：`GET /api/purchase/suggestions`
- **是否需要登录**：是（鉴权开启时；未开启鉴权的本地演示环境免登录）
- **允许角色**：见“权限”行或接口总览（写操作默认管理员，库存类操作员及以上）

| 参数 | 位置 | 类型 | 必填 | 说明 |
|---|---|---|---|---|
| months | query | integer（默认 0） | 否 | 【兼容旧参数】统计窗口（月），>0 时优先使用 |
| window_days | query | integer（默认 180） | 否 | 统计窗口（天） |
| lead_months | query | integer（默认 0） | 否 | 【兼容旧参数】采购提前期（月），>0 时优先使用 |
| lead_days | query | integer（默认 90） | 否 | 采购提前期（天） |
| safety_days | query | integer（默认 30） | 否 | 安全库存天数 |
| material_id | query | integer（默认 0） | 否 | 按物质过滤，0=全部 |
- **响应 200**：Successful Response
- **响应 422**：Validation Error（结构 HTTPValidationError）

### 在途采购列表

- **接口名称**：在途采购列表
- **接口用途**：—
- **方法/路径**：`GET /api/purchase/in-transit`
- **是否需要登录**：是（鉴权开启时；未开启鉴权的本地演示环境免登录）
- **允许角色**：见“权限”行或接口总览（写操作默认管理员，库存类操作员及以上）
- **响应 200**：Successful Response

### 登记在途采购（如有数据；无数据不影响建议）

- **接口名称**：登记在途采购（如有数据；无数据不影响建议）
- **接口用途**：—
- **方法/路径**：`POST /api/purchase/in-transit`
- **是否需要登录**：是（鉴权开启时；未开启鉴权的本地演示环境免登录）
- **允许角色**：见“权限”行或接口总览（写操作默认管理员，库存类操作员及以上）

**Body 参数（`InTransitCreate`，Content-Type: application/json）**：

| 字段 | 类型 | 必填 | 含义 | 默认/取值 |
|---|---|---|---|---|
| material_id | integer | 是 |  |  |
| quantity | number/string | 是 |  |  |
| quantity_unit | number/string | 否 |  | 瓶 |
| expected_date | number/string | 否 |  |  |
| supplier | number/string | 否 |  |  |
| remark | number/string | 否 |  |  |
- **响应 201**：Successful Response
- **响应 422**：Validation Error（结构 HTTPValidationError）

### 在途到货（转为入库请再走入库接口）

- **接口名称**：在途到货（转为入库请再走入库接口）
- **接口用途**：—
- **方法/路径**：`POST /api/purchase/in-transit/{row_id}/arrive`
- **是否需要登录**：是（鉴权开启时；未开启鉴权的本地演示环境免登录）
- **允许角色**：见“权限”行或接口总览（写操作默认管理员，库存类操作员及以上）

| 参数 | 位置 | 类型 | 必填 | 说明 |
|---|---|---|---|---|
| row_id | path | integer | 是 |  |
- **响应 200**：Successful Response
- **响应 422**：Validation Error（结构 HTTPValidationError）


## 统计

### 按月消耗统计（入库/领用/报废，按物资）

- **接口名称**：按月消耗统计（入库/领用/报废，按物资）
- **接口用途**：—
- **方法/路径**：`GET /api/stats/consumption`
- **是否需要登录**：是（鉴权开启时；未开启鉴权的本地演示环境免登录）
- **允许角色**：见“权限”行或接口总览（写操作默认管理员，库存类操作员及以上）

| 参数 | 位置 | 类型 | 必填 | 说明 |
|---|---|---|---|---|
| material_id | query | integer（默认 0） | 否 | 按物资过滤，0=全部 |
| months | query | integer（默认 6） | 否 | 统计最近多少个月 |
- **响应 200**：Successful Response
- **响应 422**：Validation Error（结构 HTTPValidationError）

### 统计总览（数量/有效库存/过期/待核验/待盘点/预警）

- **接口名称**：统计总览（数量/有效库存/过期/待核验/待盘点/预警）
- **接口用途**：—
- **方法/路径**：`GET /api/stats/overview`
- **是否需要登录**：是（鉴权开启时；未开启鉴权的本地演示环境免登录）
- **允许角色**：见“权限”行或接口总览（写操作默认管理员，库存类操作员及以上）
- **响应 200**：Successful Response

### 按检定项目统计（消耗量按项目关联物质汇总）

- **接口名称**：按检定项目统计（消耗量按项目关联物质汇总）
- **接口用途**：—
- **方法/路径**：`GET /api/stats/by-project`
- **是否需要登录**：是（鉴权开启时；未开启鉴权的本地演示环境免登录）
- **允许角色**：见“权限”行或接口总览（写操作默认管理员，库存类操作员及以上）

| 参数 | 位置 | 类型 | 必填 | 说明 |
|---|---|---|---|---|
| date_from | query | string | 否 |  |
| date_to | query | string | 否 |  |
- **响应 200**：Successful Response
- **响应 422**：Validation Error（结构 HTTPValidationError）

### 按操作人员统计（系统操作人 + 实际经手人）

- **接口名称**：按操作人员统计（系统操作人 + 实际经手人）
- **接口用途**：—
- **方法/路径**：`GET /api/stats/by-operator`
- **是否需要登录**：是（鉴权开启时；未开启鉴权的本地演示环境免登录）
- **允许角色**：见“权限”行或接口总览（写操作默认管理员，库存类操作员及以上）

| 参数 | 位置 | 类型 | 必填 | 说明 |
|---|---|---|---|---|
| date_from | query | string | 否 |  |
| date_to | query | string | 否 |  |
- **响应 200**：Successful Response
- **响应 422**：Validation Error（结构 HTTPValidationError）

### 按批次统计

- **接口名称**：按批次统计
- **接口用途**：—
- **方法/路径**：`GET /api/stats/by-batch`
- **是否需要登录**：是（鉴权开启时；未开启鉴权的本地演示环境免登录）
- **允许角色**：见“权限”行或接口总览（写操作默认管理员，库存类操作员及以上）

| 参数 | 位置 | 类型 | 必填 | 说明 |
|---|---|---|---|---|
| date_from | query | string | 否 |  |
| date_to | query | string | 否 |  |
- **响应 200**：Successful Response
- **响应 422**：Validation Error（结构 HTTPValidationError）

### 标准物质全生命周期追溯

- **接口名称**：标准物质全生命周期追溯
- **接口用途**：—
- **方法/路径**：`GET /api/stats/materials/{material_id}/trace`
- **是否需要登录**：是（鉴权开启时；未开启鉴权的本地演示环境免登录）
- **允许角色**：见“权限”行或接口总览（写操作默认管理员，库存类操作员及以上）

| 参数 | 位置 | 类型 | 必填 | 说明 |
|---|---|---|---|---|
| material_id | path | integer | 是 |  |
- **响应 200**：Successful Response
- **响应 422**：Validation Error（结构 HTTPValidationError）

### 批次全生命周期追溯

- **接口名称**：批次全生命周期追溯
- **接口用途**：—
- **方法/路径**：`GET /api/stats/batches/{batch_id}/trace`
- **是否需要登录**：是（鉴权开启时；未开启鉴权的本地演示环境免登录）
- **允许角色**：见“权限”行或接口总览（写操作默认管理员，库存类操作员及以上）

| 参数 | 位置 | 类型 | 必填 | 说明 |
|---|---|---|---|---|
| batch_id | path | integer | 是 |  |
- **响应 200**：Successful Response
- **响应 422**：Validation Error（结构 HTTPValidationError）


## 审计

### 审计日志列表（管理员；仅查询，无修改/删除接口）

- **接口名称**：审计日志列表（管理员；仅查询，无修改/删除接口）
- **接口用途**：—
- **方法/路径**：`GET /api/audit/logs`
- **是否需要登录**：是（鉴权开启时；未开启鉴权的本地演示环境免登录）
- **允许角色**：见“权限”行或接口总览（写操作默认管理员，库存类操作员及以上）

| 参数 | 位置 | 类型 | 必填 | 说明 |
|---|---|---|---|---|
| action | query | string（默认 ） | 否 | 按操作类型过滤，如 stock_out/certificate_confirm |
| target_type | query | string（默认 ） | 否 | 目标类型：material/batch/stock/certificate/device/project/user |
| target_id | query | integer（默认 0） | 否 | 目标id |
| username | query | string（默认 ） | 否 | 按操作人过滤 |
| date_from | query | string | 否 |  |
| date_to | query | string | 否 |  |
| request_id | query | string（默认 ） | 否 | 按请求幂等ID过滤 |
| limit | query | integer（默认 200） | 否 |  |
| offset | query | integer（默认 0） | 否 |  |
- **响应 200**：Successful Response
- **响应 422**：Validation Error（结构 HTTPValidationError）

### 审计动作清单

- **接口名称**：审计动作清单
- **接口用途**：—
- **方法/路径**：`GET /api/audit/actions`
- **是否需要登录**：是（鉴权开启时；未开启鉴权的本地演示环境免登录）
- **允许角色**：见“权限”行或接口总览（写操作默认管理员，库存类操作员及以上）
- **响应 200**：Successful Response


## 数据质量

### 数据质量总体统计

- **接口名称**：数据质量总体统计
- **接口用途**：—
- **方法/路径**：`GET /api/data-quality/summary`
- **是否需要登录**：是（鉴权开启时；未开启鉴权的本地演示环境免登录）
- **允许角色**：见“权限”行或接口总览（写操作默认管理员，库存类操作员及以上）
- **响应 200**：Successful Response

### 数据问题列表（分页、筛选）

- **接口名称**：数据问题列表（分页、筛选）
- **接口用途**：—
- **方法/路径**：`GET /api/data-quality/issues`
- **是否需要登录**：是（鉴权开启时；未开启鉴权的本地演示环境免登录）
- **允许角色**：见“权限”行或接口总览（写操作默认管理员，库存类操作员及以上）

| 参数 | 位置 | 类型 | 必填 | 说明 |
|---|---|---|---|---|
| level | query | string（默认 ） | 否 | 按级别筛选：P0/P1/P2/INFO，空=全部 |
| check | query | string（默认 ） | 否 | 按检查项筛选，如 cert_attachment_missing |
| page | query | integer（默认 1） | 否 | 页码，从1开始 |
| page_size | query | integer（默认 50） | 否 |  |
- **响应 200**：Successful Response
- **响应 422**：Validation Error（结构 HTTPValidationError）


## 人工核验

### 人工核验请求列表（待确认/已确认/已驳回）

- **接口名称**：人工核验请求列表（待确认/已确认/已驳回）
- **接口用途**：—
- **方法/路径**：`GET /api/verification/requests`
- **是否需要登录**：是（鉴权开启时；未开启鉴权的本地演示环境免登录）
- **允许角色**：见“权限”行或接口总览（写操作默认管理员，库存类操作员及以上）

| 参数 | 位置 | 类型 | 必填 | 说明 |
|---|---|---|---|---|
| status | query | string（默认 ） | 否 | 按状态过滤：pending/confirmed/rejected；空=全部 |
| target_type | query | string（默认 ） | 否 | 对象类型过滤，如 batch |
| target_id | query | integer（默认 0） | 否 | 对象ID过滤，0=全部 |
- **响应 200**：Successful Response
- **响应 422**：Validation Error（结构 HTTPValidationError）

### 创建人工核验待确认请求（管理员；不改核验状态）

- **接口名称**：创建人工核验待确认请求（管理员；不改核验状态）
- **接口用途**：—
- **方法/路径**：`POST /api/verification/requests`
- **是否需要登录**：是（鉴权开启时；未开启鉴权的本地演示环境免登录）
- **允许角色**：见“权限”行或接口总览（写操作默认管理员，库存类操作员及以上）

**Body 参数（`ManualVerificationCreate`，Content-Type: application/json）**：

| 字段 | 类型 | 必填 | 含义 | 默认/取值 |
|---|---|---|---|---|
| target_type | string | 否 | 待核验对象类型：batch/batch_value | batch |
| target_id | integer | 是 | 对象ID（batch 时为 batch_id） |  |
| basis | string | 是 | 提请确认的依据 |  |
| note | number/string | 否 | 提请确认的意见 |  |
- **响应 200**：Successful Response
- **响应 422**：Validation Error（结构 HTTPValidationError）

### 人工核验请求详情

- **接口名称**：人工核验请求详情
- **接口用途**：—
- **方法/路径**：`GET /api/verification/requests/{request_id}`
- **是否需要登录**：是（鉴权开启时；未开启鉴权的本地演示环境免登录）
- **允许角色**：见“权限”行或接口总览（写操作默认管理员，库存类操作员及以上）

| 参数 | 位置 | 类型 | 必填 | 说明 |
|---|---|---|---|---|
| request_id | path | integer | 是 |  |
- **响应 200**：Successful Response（结构 ManualVerificationOut）
- **响应 422**：Validation Error（结构 HTTPValidationError）

### 确认人工核验（管理员；确认人=当前登录账号，写入 human_verified 与审计）

- **接口名称**：确认人工核验（管理员；确认人=当前登录账号，写入 human_verified 与审计）
- **接口用途**：—
- **方法/路径**：`POST /api/verification/requests/{request_id}/confirm`
- **是否需要登录**：是（鉴权开启时；未开启鉴权的本地演示环境免登录）
- **允许角色**：见“权限”行或接口总览（写操作默认管理员，库存类操作员及以上）

| 参数 | 位置 | 类型 | 必填 | 说明 |
|---|---|---|---|---|
| request_id | path | integer | 是 |  |
- **响应 200**：Successful Response（结构 ManualVerificationOut）
- **响应 422**：Validation Error（结构 HTTPValidationError）

### 驳回人工核验请求（管理员）

- **接口名称**：驳回人工核验请求（管理员）
- **接口用途**：—
- **方法/路径**：`POST /api/verification/requests/{request_id}/reject`
- **是否需要登录**：是（鉴权开启时；未开启鉴权的本地演示环境免登录）
- **允许角色**：见“权限”行或接口总览（写操作默认管理员，库存类操作员及以上）

| 参数 | 位置 | 类型 | 必填 | 说明 |
|---|---|---|---|---|
| request_id | path | integer | 是 |  |

**Body 参数（`ManualVerificationRejectBody`，Content-Type: application/json）**：

| 字段 | 类型 | 必填 | 含义 | 默认/取值 |
|---|---|---|---|---|
| reason | string | 是 | 驳回原因 |  |
- **响应 200**：Successful Response（结构 ManualVerificationOut）
- **响应 422**：Validation Error（结构 HTTPValidationError）


## 单位换算

### 包装/单位换算关系列表

- **接口名称**：包装/单位换算关系列表
- **接口用途**：—
- **方法/路径**：`GET /api/unit-conversions`
- **是否需要登录**：是（鉴权开启时；未开启鉴权的本地演示环境免登录）
- **允许角色**：见“权限”行或接口总览（写操作默认管理员，库存类操作员及以上）

| 参数 | 位置 | 类型 | 必填 | 说明 |
|---|---|---|---|---|
| material_id | query | integer（默认 0） | 否 | 按物质过滤；0=全部 |
| from_unit | query | string（默认 ） | 否 | 按源单位过滤 |
| to_unit | query | string（默认 ） | 否 | 按目标单位过滤 |
- **响应 200**：Successful Response
- **响应 422**：Validation Error（结构 HTTPValidationError）

### 新增换算关系（管理员）

- **接口名称**：新增换算关系（管理员）
- **接口用途**：—
- **方法/路径**：`POST /api/unit-conversions`
- **是否需要登录**：是（鉴权开启时；未开启鉴权的本地演示环境免登录）
- **允许角色**：见“权限”行或接口总览（写操作默认管理员，库存类操作员及以上）

**Body 参数（`UnitConversionCreate`，Content-Type: application/json）**：

| 字段 | 类型 | 必填 | 含义 | 默认/取值 |
|---|---|---|---|---|
| material_id | number/string | 否 | 物质ID（None=全局换算） |  |
| from_unit | string | 是 | 源单位，如 盒/瓶/mL |  |
| to_unit | string | 是 | 目标单位，如 支/mL |  |
| factor | number/string | 是 | 换算因子：1 from_unit = factor to_unit |  |
| source | number/string | 否 | manual/import/certificate |  |
- **响应 201**：Successful Response（结构 UnitConversionOut）
- **响应 422**：Validation Error（结构 HTTPValidationError）

### 修改换算因子（管理员）

- **接口名称**：修改换算因子（管理员）
- **接口用途**：—
- **方法/路径**：`PUT /api/unit-conversions/{conv_id}`
- **是否需要登录**：是（鉴权开启时；未开启鉴权的本地演示环境免登录）
- **允许角色**：见“权限”行或接口总览（写操作默认管理员，库存类操作员及以上）

| 参数 | 位置 | 类型 | 必填 | 说明 |
|---|---|---|---|---|
| conv_id | path | integer | 是 |  |

**Body 参数（`UnitConversionUpdate`，Content-Type: application/json）**：

| 字段 | 类型 | 必填 | 含义 | 默认/取值 |
|---|---|---|---|---|
| factor | number/string | 否 | 换算因子（必填且大于0） |  |
| source | number/string | 否 |  |  |
- **响应 200**：Successful Response（结构 UnitConversionOut）
- **响应 422**：Validation Error（结构 HTTPValidationError）

### 删除换算关系（管理员）

- **接口名称**：删除换算关系（管理员）
- **接口用途**：—
- **方法/路径**：`DELETE /api/unit-conversions/{conv_id}`
- **是否需要登录**：是（鉴权开启时；未开启鉴权的本地演示环境免登录）
- **允许角色**：见“权限”行或接口总览（写操作默认管理员，库存类操作员及以上）

| 参数 | 位置 | 类型 | 必填 | 说明 |
|---|---|---|---|---|
| conv_id | path | integer | 是 |  |
- **响应 200**：Successful Response
- **响应 422**：Validation Error（结构 HTTPValidationError）

