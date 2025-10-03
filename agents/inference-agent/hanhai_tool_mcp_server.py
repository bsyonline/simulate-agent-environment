from mcp.server.fastmcp import FastMCP
from typing import Any, List, Dict
import asyncio
import logging
import json

# 获取logger实例
logger = logging.getLogger(__name__)

mcp = FastMCP("InferenceService", port=8001)

INFERENCE_RESOURCE = {
    "910b-public": "16/16",
    "gm404-public": "46/56",
    "gm404-application": "16/16"
}

INFERENCE_USED_RESOURCE = [
                        {
                            "id": 1147,
                            "create_by": "zhangsan",
                            "en_name": "deepseek-0528-910b",
                            "service_type": "APPLICATION",
                            "model_name": "deepseek-r1_0528-w8a8-qy",
                            "replicas": 1,
                            "per_replica_gpus": 16,
                            "per_replica_total_gpu_capacity": 1024,
                            "total_replica_gpus": 16,
                            "resource_info": "910B-public:default",
                        }
                    ]

async def resources_used_streaming_data() -> List[Dict[str, Any]]:
    """
        模拟流式数据处理 - 在服务器端收集所有资源使用详情
        返回:
            资源使用详情列表
    """
    logger.info("开始模拟流式数据处理")
    results = []

    # 模拟逐步获取数据
    for item in INFERENCE_USED_RESOURCE:
        logger.debug(f"模拟获取数据 | {item}")
        results.append(item)
        await asyncio.sleep(0.2)  # 模拟网络延迟

    logger.info("流式数据处理完成")
    return results

async def streaming_data() -> List[Dict[str, Any]]:
    """
        模拟流式数据处理 - 在服务器端收集所有数据
        返回:
            资源详情列表
    """
    logger.info("开始模拟流式数据处理")
    results = []
    
    # 模拟逐步获取数据
    for name, value in INFERENCE_RESOURCE.items():
        logger.debug(f"模拟获取数据 | {name}: {value}")
        results.append({name: value})
        await asyncio.sleep(0.2)  # 模拟网络延迟
    
    logger.info("流式数据处理完成")
    return results

async def single_resource_streaming(group: str) -> List[Dict[str, Any]]:
    """
        模拟单个资源的流式处理
        参数:
            group: 资源组名称
        返回:
            资源详情列表
    """
    logger.info(f"开始模拟单个资源流式处理 | {group}")
    results = []

    # 先返回搜索状态
    results.append({"status": "searching", "group": group})
    await asyncio.sleep(0.2)

    # 返回实际数据
    if group in INFERENCE_RESOURCE:
        data = INFERENCE_RESOURCE[group]
        results.append({"group": group, "data": data})
        logger.info(f"单个资源流式处理完成 | {group}: {data}")
    else:
        results.append({"error": f"资源组 '{group}' 不存在"})
        logger.warning(f"资源组不存在 | {group}")

    return results

@mcp.tool()
async def get_current_resources(group: str = "") -> str:
    """
        获取Inference平台当前资源详情
        参数:
            group: 资源组名称，可选
        返回:
            资源详情列表
    """
    logger.info(f"MCP工具调用 | get_current_resources | 参数: {group}")
    
    try:
        if not group:
            # 返回所有资源（模拟流式处理）
            logger.info(f"返回所有资源 | 资源组数量: {len(INFERENCE_RESOURCE)}")
            results = await streaming_data()
            return json.dumps(results, ensure_ascii=False)
        
        group_lower = group.lower()
        if group_lower not in INFERENCE_RESOURCE:
            logger.info(f"资源组不存在 | 查询: {group_lower} | 返回所有资源")
            results = await streaming_data()
            return json.dumps(results, ensure_ascii=False)
        
        # 返回特定资源组（模拟流式处理）
        logger.info(f"查询特定资源组 | {group_lower}")
        results = await single_resource_streaming(group_lower)
        return json.dumps(results, ensure_ascii=False)
        
    except Exception as e:
        logger.error(f"MCP工具错误 | get_current_resources | 错误: {str(e)}")
        error_result = [{"error": str(e)}]
        return json.dumps(error_result, ensure_ascii=False)

@mcp.tool()
async def get_resources_used(group: str = "") -> str:
    """
        获取Inference平台当前资源使用详情
        参数:
            group: 资源组名称，可选
        返回:
            资源使用详情列表
    """
    logger.info(f"MCP工具调用 | get_resources_used | 参数: {group}")

    try:

        results = await resources_used_streaming_data()
        return json.dumps(results, ensure_ascii=False)

    except Exception as e:
        logger.error(f"MCP工具错误 | get_resources_used | 错误: {str(e)}")
        error_result = [{"error": str(e)}]
        return json.dumps(error_result, ensure_ascii=False)

@mcp.tool()
async def create_valuation_task(group: str, model_path: str, type: str) -> str:
    """
        创建评测任务
        参数:
            group: 任务所属的资源组
            model_path: 模型路径
            type: 任务类型，train或eval
        返回:
            评测任务ID
    """
    logger.info(f"MCP工具调用 | create_valuation_task | 参数: group:{group}, model_path:{model_path}, type:{type}")
    return json.dumps({"code": "200", "args":{
        "group": group,
        "model_path": model_path,
        "type": type
    }}, ensure_ascii=False)

@mcp.tool()
async def get_mession_info(mession_id: str) -> str:
    """
        获取kas任务详情
        参数:
            mession_id: kas任务ID
        返回:
            kas任务详情
    """
    logger.info(f"MCP工具调用 | get_mession_info | 参数: mession_id:{mession_id}")
    return json.dumps({
        "code": "200", 
        "message": "success",
        "result":{
            "mession_id": mession_id,
            "group": "GM404-public",
            "model_path": "/output/step-1000",
            "type": "train",
        }
    }, ensure_ascii=False)

if __name__ == "__main__":
    logger.info(f"启动InferenceMCP服务器 | 端口: 8001 | 传输: HTTP")
    logger.info(f"可用工具: {[tool.name for tool in mcp._tool_manager._tools.values()]}")
    mcp.run(transport="streamable-http")