from fastapi import APIRouter, WebSocket, WebSocketDisconnect
from fastapi.responses import HTMLResponse
from typing import Dict, Any
from prompts import WELCOME_MESSAGE
import inference_service
import logging
import os
import uuid
import time

# 获取logger实例
logger = logging.getLogger(__name__)

router = APIRouter(prefix="/inference-agent", tags=["inference-agent"])

# 存储活跃的 WebSocket 连接
active_connections = []

@router.get("/test")
async def test() -> Dict[str, Any]:
    return {"result": [{"content": "inference-agent"}]}

    
@router.get("/chat")
async def get():
    """返回聊天页面"""
    # 读取模板文件
    template_path = os.path.join(os.path.dirname(__file__), "..", "..", "templates", "chat.html")
    with open(template_path, "r", encoding="utf-8") as f:
        html_content = f.read()
    return HTMLResponse(html_content)

@router.websocket("/ws")
async def websocket_endpoint(websocket: WebSocket):
    """WebSocket 聊天端点"""
    # 为每个连接生成唯一ID
    client_id = str(uuid.uuid4())[:8]
    
    # 接受连接
    await websocket.accept()
    # 将连接添加到活跃连接列表
    active_connections.append(websocket)
    
    # 发送欢迎消息
    welcome_message = WELCOME_MESSAGE
    await websocket.send_text(welcome_message)
    
    log_websocket_event(logger, 'connect', client_id, f"WebSocket连接已建立，当前活跃连接: {len(active_connections)}")
    
    try:
        while True:
            # 接收消息
            data = await websocket.receive_text()
            
            # 处理ping消息，保持连接活跃
            if data.strip().lower() == 'ping':
                await websocket.send_text('pong')
                log_websocket_event(logger, 'ping', client_id, "心跳检测")
                continue
            
            log_websocket_event(logger, 'message', client_id, f"收到用户消息: {data[:50]}{'...' if len(data) > 50 else ''}")
            
            # 逐chunk流式发送AI回复
            chunk_count = 0
            start_time = None
            
            try:
                logger.info(f"开始AI处理 | 客户端: {client_id} | 消息长度: {len(data)}")
                
                async for chunk in inference_service.supervisor(text=data):
                    chunk_count += 1
                    
                    # 从新的结构化响应中提取内容 - 调试信息
                    resp = ""
                    chunk_type = chunk.get("type", "unknown")
                    logger.info(f"收到chunk | 客户端: {client_id} | chunk: {chunk_count} | 类型: {chunk_type} | 完整数据: {chunk}")
                    
                    if chunk.get("type") == "content":
                        resp = chunk.get("content", "")
                        logger.info(f"内容chunk | 客户端: {client_id} | chunk: {chunk_count} | 内容: {repr(resp)}")
                    elif chunk.get("type") == "tool_call":
                        # 工具调用信息，可以选择性显示或跳过
                        tool_calls = chunk.get("tool_calls", [])
                        logger.info(f"工具调用 | 客户端: {client_id} | chunk: {chunk_count} | 工具数量: {len(tool_calls)}")
                        # 可以选择不发送工具调用信息到前端，或者格式化为友好文本
                        continue
                    elif chunk.get("type") == "other":
                        # 其他消息，根据需要处理
                        other_msg = chunk.get("message", "")
                        logger.debug(f"其他消息 | 客户端: {client_id} | chunk: {chunk_count} | 内容: {other_msg[:50]}{'...' if len(other_msg) > 50 else ''}")
                        resp = other_msg
                    elif chunk.get("type") == "raw":
                        # 原始内容
                        raw_content = chunk.get("content", "")
                        logger.debug(f"原始内容 | 客户端: {client_id} | chunk: {chunk_count} | 内容: {raw_content[:50]}{'...' if len(raw_content) > 50 else ''}")
                        resp = raw_content
                    else:
                        logger.warning(f"未知chunk类型 | 客户端: {client_id} | chunk: {chunk_count} | 类型: {chunk_type}")
                        # 尝试获取原始内容
                        resp = chunk.get("content", chunk.get("message", ""))
                    
                    if resp:  # 只要不为None就处理
                        if start_time is None:
                            start_time = time.time()  # 记录第一个chunk的时间
                            logger.info(f"首chunk到达 | 客户端: {client_id} | chunk: {chunk_count}")
                        
                        # 立即发送这个chunk给客户端，实现流式效果
                        try:
                            await websocket.send_text(resp)
                            logger.debug(f"发送chunk | 客户端: {client_id} | chunk: {chunk_count} | 内容: {repr(resp[:50])}{'...' if len(resp) > 50 else ''}")
                        except Exception as e:
                            logger.error(f"发送chunk失败 | 客户端: {client_id} | chunk: {chunk_count} | 错误: {e}")
                            # 如果发送失败，继续处理下一个chunk，而不是中断整个流程
                            continue
                    else:
                        logger.debug(f"跳过空chunk | 客户端: {client_id} | chunk: {chunk_count}")
                
                # 记录处理结果
                if chunk_count > 0:
                    logger.info(f"AI处理完成 | 客户端: {client_id} | 总chunk数: {chunk_count}")
                    
            except Exception as e:
                logger.error(f"AI处理错误 | 客户端: {client_id} | 错误: {str(e)}", exc_info=True)
                await websocket.send_text("抱歉，处理您的请求时出现错误。")
                
    except WebSocketDisconnect:
        # 客户端断开连接
        if websocket in active_connections:
            active_connections.remove(websocket)
        log_websocket_event(logger, 'disconnect', client_id, f"WebSocket连接已断开，剩余活跃连接: {len(active_connections)}")
    except Exception as e:
        logger.error(f"WebSocket异常 | 客户端: {client_id} | 错误: {str(e)}", exc_info=True)
        if websocket in active_connections:
            active_connections.remove(websocket)