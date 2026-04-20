"""
通用HTTP请求工具模块

功能：
- 统一的HTTP请求处理
- 自动代理配置
- 统一的错误处理
- API请求自动记录到数据库

使用方式：
    from Common.http_utils import http_request

    result = http_request("https://api.example.com/data")
    if result["success"]:
        print(result["text"])
"""
import requests
from requests.exceptions import *
from Common.pgdb_common import insert_api_record

# 默认请求头
DEFAULT_HEADERS = {
    "User-Agent": "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/128.0.0.0 Safari/537.36",
    "Accept": "application/json, text/html, application/xhtml+xml, application/xml;q=0.9,*/*;q=0.8",
    "Accept-Language": "en-US,en;q=0.5",
}


# ------------------------------
# 获取代理配置
# ------------------------------
def get_proxy():
    """
    获取系统代理配置

    功能：
    - 自动读取系统代理设置
    - 移除ftp代理（通常不需要）

    返回：
        dict: 代理配置字典
    """
    proxy = requests.utils.getproxies()
    proxy = {key: value.split('://')[1] for key, value in proxy.items()}
    proxy.pop('ftp', None)
    return proxy


# ------------------------------
# 通用HTTP请求
# ------------------------------
def http_request(url, method="GET", headers=None, params=None, data=None,
                 timeout=30, use_proxy=True, record_api=True):
    """
    通用HTTP请求方法

    功能：
    - 统一的请求/响应处理
    - 自动错误捕获和分类
    - 可选的API请求记录

    参数：
        url: 请求URL
        method: 请求方法 GET/POST
        headers: 自定义请求头（会与默认头合并）
        params: URL查询参数
        data: POST请求体数据
        timeout: 超时时间（秒）
        use_proxy: 是否使用系统代理
        record_api: 是否记录到api_request_records表

    返回：
        dict: {
            "success": bool,        # 请求是否成功
            "status_code": int,     # HTTP状态码
            "content": bytes,       # 响应原始内容
            "text": str,            # 响应文本内容
            "error": str,           # 错误信息
            "request_id": int       # API记录ID
        }
    """
    # 合并请求头
    req_headers = {**DEFAULT_HEADERS, **(headers or {})}
    proxy = get_proxy() if use_proxy else None

    # 初始化返回结果
    result = {
        "success": False,
        "status_code": None,
        "content": None,
        "text": None,
        "error": None,
        "request_id": None
    }

    print(f"DEBUG: 发起请求: {method} {url}")

    try:
        # 发送请求
        if method.upper() == "GET":
            response = requests.get(url, params=params, headers=req_headers,
                                    timeout=timeout, proxies=proxy)
        else:
            response = requests.post(url, params=params, data=data, headers=req_headers,
                                     timeout=timeout, proxies=proxy)

        # 检查HTTP状态
        response.raise_for_status()

        # 请求成功
        result["success"] = True
        result["status_code"] = response.status_code
        result["content"] = response.content
        result["text"] = response.text
        print(f"DEBUG: 请求成功: {response.status_code}")

    except Timeout:
        result["error"] = "请求超时"
        print(f"WARNING: 请求超时: {url}")

    except ConnectionError:
        result["error"] = "连接失败"
        print(f"WARNING: 连接失败: {url}")

    except HTTPError as e:
        result["status_code"] = response.status_code if 'response' in locals() else None
        result["error"] = f"HTTP错误: {str(e)}"
        print(f"WARNING: HTTP错误: {result['status_code']} - {url}")

    except RequestException as e:
        result["error"] = f"请求异常: {str(e)}"
        print(f"WARNING: 请求异常: {e}")

    except Exception as e:
        result["error"] = f"未知错误: {str(e)}"
        print(f"ERROR: 未知错误: {e}")

    # 记录API请求到数据库
    if record_api:
        result["request_id"] = insert_api_record(
            method=method,
            url=url,
            code=result["status_code"],
            content=result["error"] or result["text"] or ""
        )

    return result


# ------------------------------
# 构建带参数的完整URL
# ------------------------------
def build_url(base_url, params):
    """
    构建带参数的完整URL

    功能：
    - 将参数字典转换为URL查询字符串

    参数：
        base_url: 基础URL
        params: 参数字典

    返回：
        str: 完整URL

    示例：
        build_url("https://api.example.com", {"key": "value", "id": 123})
        # 返回: "https://api.example.com?key=value&id=123"
    """
    if not params:
        return base_url
    param_str = "&".join([f"{k}={v}" for k, v in params.items()])
    return f"{base_url}?{param_str}" if "?" not in base_url else f"{base_url}&{param_str}"