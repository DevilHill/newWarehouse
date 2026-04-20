"""
数据库操作模块

功能：
- 统一的数据库配置管理
- 通用的数据插入方法（支持冲突去重）
- 账号数据查询
- API请求记录

使用方式：
    from Common.pgdb_common import insert_posts, insert_comments, get_active_accounts
"""
import psycopg2

# 数据库连接配置
DB_CONFIG = {
    "dbname": "postgres",
    "user": "postgres",
    "password": "123456",
    "host": "localhost",
    "port": "5432"
}


# ------------------------------
# 通用插入方法
# ------------------------------
def insert_records(table_name, records, conflict_columns, progress_interval=100):
    """
    通用插入记录方法

    功能：
    - 动态构建SQL语句
    - 支持ON CONFLICT冲突处理（去重）
    - 单条事务提交，失败不影响其他记录
    - 记录插入进度

    参数：
        table_name: 表名
        records: 记录列表（字典格式）
        conflict_columns: 冲突列名，用于ON CONFLICT判断
        progress_interval: 进度显示间隔（默认100条）

    返回：
        tuple: (成功插入数, 跳过重复数, 失败数)
    """
    if not records:
        print(f"没有数据需要插入到 {table_name}")
        return 0, 0, 0

    total = len(records)
    inserted = 0  # 成功插入数
    failed = 0    # 失败数
    failed_logs = []  # 失败详情

    # 动态构建SQL语句
    columns = list(records[0].keys())
    columns_str = ", ".join(columns)
    placeholders = ", ".join([f"%({col})s" for col in columns])
    conflict_str = ", ".join(conflict_columns) if isinstance(conflict_columns, list) else conflict_columns

    insert_sql = f"""
        INSERT INTO {table_name} ({columns_str})
        VALUES ({placeholders})
        ON CONFLICT ({conflict_str}) DO NOTHING
        RETURNING id;
    """

    print(f"开始插入数据到 {table_name}，共 {total} 条")

    connection = None
    try:
        connection = psycopg2.connect(**DB_CONFIG)
        conn = connection

        # 逐条插入，单条事务
        for i, record in enumerate(records):
            try:
                cursor = conn.cursor()
                cursor.execute(insert_sql, record)
                result = cursor.fetchone()
                cursor.close()
                conn.commit()

                # fetchone()有返回值表示插入成功，None表示冲突跳过
                if result:
                    inserted += 1

            except Exception as e:
                # 单条失败回滚，不影响其他记录
                conn.rollback()
                failed += 1
                failed_logs.append({
                    "record_id": record.get("post_id") or record.get("comment_id") or record.get("id", "unknown"),
                    "error": str(e)
                })
                print(f"ERROR: 插入失败 [{record.get('post_id', 'unknown')}]: {e}")

            # 进度显示
            if (i + 1) % progress_interval == 0:
                print(f"进度: {i + 1}/{total}")

    except Exception as error:
        print(f"ERROR: 数据库连接错误: {error}")

    finally:
        if connection:
            connection.close()

    # 统计结果
    skipped = total - inserted - failed

    print(f"插入完成: 成功 {inserted} 条, 跳过重复 {skipped} 条, 失败 {failed} 条")

    if failed_logs and failed <= 10:
        print("失败详情:")
        for item in failed_logs[:10]:
            print(f"  - {item['record_id']}: {item['error']}")

    return inserted, skipped, failed


# ------------------------------
# 插入帖子数据
# ------------------------------
def insert_posts(posts, platform):
    """
    插入帖子数据到 social_posts 表

    参数：
        posts: 帖子列表
        platform: 平台名称（twitter/reddit/youtube）

    返回：
        tuple: (成功插入数, 跳过数)
    """
    print(f"准备插入 {platform} 帖子数据: {len(posts)} 条")
    inserted, skipped, _ = insert_records(
        table_name="social_posts",
        records=posts,
        conflict_columns=["platform", "post_id"],
        progress_interval=100
    )
    return inserted, skipped


# ------------------------------
# 插入评论数据
# ------------------------------
def insert_comments(comments):
    """
    插入评论数据到 social_post_comments 表

    参数：
        comments: 评论列表

    返回：
        tuple: (成功插入数, 失败数)
    """
    print(f"准备插入评论数据: {len(comments)} 条")
    inserted, skipped, failed = insert_records(
        table_name="social_post_comments",
        records=comments,
        conflict_columns=["platform", "comment_id"],
        progress_interval=100
    )
    return inserted, failed


# ------------------------------
# 插入API请求记录
# ------------------------------
def insert_api_record(method, url, code, content):
    """
    记录API请求到 api_request_records 表

    功能：
    - 记录每次API请求的详细信息
    - 用于请求追踪和问题排查

    参数：
        method: 请求方法（GET/POST）
        url: 请求URL
        code: 响应状态码
        content: 响应内容

    返回：
        int: 记录ID
    """
    sql = """
        INSERT INTO api_request_records
        (request_method, request_url, response_code, response_content)
        VALUES (%s, %s, %s, %s)
        RETURNING id
    """

    try:
        with psycopg2.connect(**DB_CONFIG) as conn:
            with conn.cursor() as cur:
                cur.execute(sql, (method, url, code, content))
                request_id = cur.fetchone()[0]
                print(f"DEBUG: API请求记录已保存: ID={request_id}, URL={url[:50]}...")
                return request_id
    except Exception as e:
        print(f"ERROR: 保存API请求记录失败: {e}")
        return None


# ------------------------------
# 获取活跃监控的账号列表
# ------------------------------
def get_active_accounts(platform=None):
    """
    从数据库 social_accounts 表获取活跃监控的账号列表

    功能：
    - 查询 is_active_monitoring = true 的账号
    - 支持按平台筛选

    参数：
        platform: 可选，筛选指定平台的账号

    返回：
        list: 活跃账号列表，每个账号为字典格式
    """
    sql = """
        SELECT id, platform, handle, display_name, account_type,
               brand_id, profile_url, follower_count, post_count
        FROM social_accounts
        WHERE is_active_monitoring = true
    """
    if platform:
        sql += " AND platform = %s"

    accounts = []

    try:
        with psycopg2.connect(**DB_CONFIG) as conn:
            with conn.cursor() as cur:
                if platform:
                    cur.execute(sql, (platform,))
                else:
                    cur.execute(sql)

                columns = [desc[0] for desc in cur.description]
                for row in cur.fetchall():
                    account = dict(zip(columns, row))
                    accounts.append(account)

        print(f"获取活跃账号: {len(accounts)} 个" + (f" (平台: {platform})" if platform else ""))

    except Exception as e:
        print(f"ERROR: 获取账号数据失败: {e}")

    return accounts


# ------------------------------
# 判断帖子是否已存在
# ------------------------------
def is_post_exists(post_id, platform):
    """
    判断帖子是否已存在于数据库

    参数：
        post_id: 帖子ID
        platform: 平台名称

    返回：
        bool: 是否存在
    """
    try:
        with psycopg2.connect(**DB_CONFIG) as conn:
            with conn.cursor() as cur:
                cur.execute("""
                    SELECT 1 FROM social_posts
                    WHERE post_id = %s AND platform = %s
                """, (post_id, platform))
                return cur.fetchone() is not None
    except Exception as e:
        print(f"ERROR: 查询帖子是否存在失败: {e}")
        return False