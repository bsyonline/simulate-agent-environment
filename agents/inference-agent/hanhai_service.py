import asyncio
import os
from typing import AsyncGenerator
from dotenv import load_dotenv

from langchain_mcp_adapters.client import MultiServerMCPClient
from langgraph.graph import StateGraph, MessagesState, START, END
from langgraph.prebuilt import ToolNode, tools_condition
from langchain_openai import ChatOpenAI
from langchain_core.prompts import ChatPromptTemplate
from langgraph.checkpoint.memory import InMemorySaver
from langchain_core.messages import HumanMessage, SystemMessage
import logging
from prompts import INFERENCE_ASSISTANT_QUERY_RESOURCES_PROMPT, INFERENCE_CONVERSATION_QUERY_RESOURCES_GUIDE

# 加载环境变量
load_dotenv()

# 获取API key
api_key = os.getenv("API_KEY")
base_url = os.getenv("BASE_URL")
model_name = os.getenv("MODEL_NAME")

# 初始化logger
logger = logging.getLogger(__name__)

class ModelFactory:
    """ChatOpenAI模型工厂，用于复用模型实例"""
    
    def __init__(self, api_key: str):
        self.api_key = api_key
        self._models = {}
    
    def get_model(self, streaming: bool = False):
        """
        获取ChatOpenAI模型实例
        
        Args:
            streaming: 是否启用流式输出
            
        Returns:
            ChatOpenAI: 模型实例
        """
        key = f"streaming_{streaming}"
        
        if key not in self._models:
            self._models[key] = ChatOpenAI(
                model=model_name,
                api_key=self.api_key,
                base_url=base_url,
                streaming=streaming
            )
        
        return self._models[key]


class ClientFactory:
    """MCP客户端工厂，用于复用MultiServerMCPClient实例"""
    
    def __init__(self):
        self._clients = {}
    
    def get_client(self, config_name: str = "inference"):
        """
        获取MultiServerMCPClient实例
        
        Args:
            config_name: 配置名称
            
        Returns:
            MultiServerMCPClient: 客户端实例
        """
        if config_name not in self._clients:
            if config_name == "inference":
                self._clients[config_name] = MultiServerMCPClient(
                    {
                        "inference": {
                            "url": "http://localhost:8001/mcp",
                            "transport": "streamable_http",
                        }
                    },
                )
            else:
                raise ValueError(f"Unknown client config: {config_name}")
        
        return self._clients[config_name]


class InferenceService:
    """Inference平台查询服务"""
    
    def __init__(self):
        # 初始化模型工厂
        self.model_factory = ModelFactory(api_key)
        # 初始化客户端工厂
        self.client_factory = ClientFactory()
        # 添加记忆保存器
        self.memory = InMemorySaver()

    async def supervisor(self, text: str, session_id: str = "default") -> AsyncGenerator[dict, None]:
        """
        Inference平台supervisor
        
        Args:
            text: 输入文本
            session_id: 会话ID，用于记忆管理
            
        Yields:
            dict: 流式响应结果块
        """
        try:
            # 获取模型实例（使用工厂复用，启用流式输出）
            model = self.model_factory.get_model(streaming=True)
            
            # 获取MCP客户端（使用工厂复用）
            client = self.client_factory.get_client("inference")

            # 获取所有可用的工具
            tools = await client.get_tools()
            logger.info(f"可用工具: {[tool.name for tool in tools]}")

            # 将工具绑定到模型
            model_with_tools = model.bind_tools(tools)
            
            # 创建工具节点
            tool_node = ToolNode(tools)

            # 使用图的历史状态，而不是每次都重新格式化
            input_messages = [HumanMessage(content=text)]

            # 定义模型调用函数 (流式版本)
            async def call_model(state: MessagesState):
                messages = state["messages"]
                response = await model_with_tools.ainvoke(messages)
                return {"messages": [response]}
            
            # 构建图
            builder = StateGraph(MessagesState)
            builder.add_node("call_model", call_model)
            builder.add_node("tools", tool_node)
            
            builder.add_edge(START, "call_model")
            builder.add_conditional_edges(
                "call_model",
                lambda state: "tools" if hasattr(state["messages"][-1], 'tool_calls') and state["messages"][-1].tool_calls else END,
                {"tools": "tools", END: END}
            )
            builder.add_edge("tools", "call_model")
            
            config = {"configurable": {"thread_id": session_id}}

            # 编译图
            graph = builder.compile(checkpointer=self.memory)

            chat_template = ChatPromptTemplate.from_messages([
                ("system", INFERENCE_ASSISTANT_QUERY_RESOURCES_PROMPT),
                ("human", "{concept}"),
                ("system", INFERENCE_CONVERSATION_QUERY_RESOURCES_GUIDE)
            ])
            
            tools_info = "\n".join([f"- {tool.name}: {tool.description}" for tool in tools])
            formatted_chat = chat_template.format_messages(
                tools_info=tools_info,
                concept=text
            )

            logger.info(f"格式化对话: {len(str(formatted_chat))} 字符")
            
            chunk_count = 0
            async for chunk in graph.astream({"messages": formatted_chat}, config=config, stream_mode="messages"):
                chunk_count += 1
                
                # 处理不同类型的chunk
                if isinstance(chunk, tuple) and len(chunk) == 2:
                    # 元组格式: (message, metadata)
                    message, metadata = chunk
                    
                    if hasattr(message, 'content'):
                        # AIMessageChunk 或 AIMessage
                        content = message.content
                        if content:  # 只记录非空内容
                            logger.info(f"流式内容 | chunk: {chunk_count} | 长度: {len(content)} | 内容: {content[:50]}{'...' if len(content) > 50 else ''}")
                            # 生成干净的响应内容
                            yield {
                                "type": "content",
                                "content": content,
                                "chunk_id": chunk_count,
                                "metadata": metadata if isinstance(metadata, dict) else {}
                            }
                    elif hasattr(message, 'tool_calls') and message.tool_calls:
                        # 工具调用信息
                        logger.info(f"工具调用 | chunk: {chunk_count} | 工具数量: {len(message.tool_calls)}")
                        yield {
                            "type": "tool_call",
                            "tool_calls": message.tool_calls,
                            "chunk_id": chunk_count,
                            "metadata": metadata if isinstance(metadata, dict) else {}
                        }
                    else:
                        # 其他类型的消息
                        logger.info(f"其他消息 | chunk: {chunk_count} | 类型: {type(message).__name__}")
                        yield {
                            "type": "other",
                            "message": str(message) if message else "",
                            "chunk_id": chunk_count,
                            "metadata": metadata if isinstance(metadata, dict) else {}
                        }
                        
                else:
                    # 直接的消息对象或其他格式
                    logger.info(f"直接chunk | chunk: {chunk_count} | 类型: {type(chunk).__name__} | 内容: {str(chunk)[:50]}{'...' if len(str(chunk)) > 50 else ''}")
                    yield {
                        "type": "raw",
                        "content": str(chunk),
                        "chunk_id": chunk_count,
                        "chunk_type": type(chunk).__name__
                    }

            logger.info(f"流式处理完成 | 总chunk数: {chunk_count}")
            
        except Exception as e:
            logger.error(f"Error in superviser_stream: {e}", exc_info=True)
            yield {"result": "我无法回答您的这个问题。您可以换一个问题。"}


    async def query_resources(self, query_text: str = "Inference平台当前资源情况") -> dict:
        """
        查询Inference平台资源
        
        Args:
            query_text: 查询文本
            
        Returns:
            dict: 查询结果
        """
        # 获取模型实例（使用工厂复用）
        model = self.model_factory.get_model(streaming=False)

        # 获取MCP客户端（使用工厂复用）
        client = self.client_factory.get_client("inference")
        
        # 获取所有可用的工具
        tools = await client.get_tools()
        print(f"Available tools: {[tool.name for tool in tools]}")
        
        # 将工具绑定到模型
        model_with_tools = model.bind_tools(tools)
        
        # 创建工具节点
        tool_node = ToolNode(tools)
        
        # 定义模型调用函数
        async def call_model(state: MessagesState):
            messages = state["messages"]
            response = await model_with_tools.ainvoke(messages)
            return {"messages": [response]}
        
        # 构建图
        builder = StateGraph(MessagesState)
        builder.add_node("call_model", call_model)
        builder.add_node("tools", tool_node)
        
        builder.add_edge(START, "call_model")
        builder.add_conditional_edges(
            "call_model",
            tools_condition,
            {"tools": "tools", END: END}
        )
        builder.add_edge("tools", "call_model")
        
        # 编译图
        graph = builder.compile()
        try:
            chat_template = ChatPromptTemplate.from_messages([
                ("system", INFERENCE_ASSISTANT_QUERY_RESOURCES_PROMPT),
                ("human", "{concept}"),
                ("system", INFERENCE_CONVERSATION_QUERY_RESOURCES_GUIDE)
            ])
            
            tools_info = "\n".join([f"- {tool.name}: {tool.description}" for tool in tools])
            formatted_chat = chat_template.format_messages(
                tools_info=tools_info,
                concept=query_text
            )

            result = await graph.ainvoke({"messages": formatted_chat})
            
            # 提取最终回复
            final_message = result["messages"][-1]
            if hasattr(final_message, 'content'):
                return {"result": final_message.content}
            else:
                return {"result": str(final_message)}
                
        except Exception as e:
            return {"result": f"查询过程中发生错误: {str(e)}"}

# 全局实例
inference_service = InferenceService()