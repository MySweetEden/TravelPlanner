import os
import random
import chainlit as cl
import pandas as pd
from google.adk.agents import Agent
from google.adk.runners import Runner
from google.adk.models import Gemini
from google.adk.tools import google_search
from google.adk.tools import FunctionTool
# AgentToolが利用可能か不明なため、google.adk.toolsからインポートを試みる
# もしエラーになる場合は、google.adk.tools.agent_toolなどからインポートが必要
try:
    from google.adk.tools import AgentTool
except ImportError:
    # フォールバック: 直接モジュールからインポートを試みる（存在する場合）
    from google.adk.tools.agent_tool import AgentTool

from google.adk.sessions import InMemorySessionService
from google.genai import types

from dotenv import load_dotenv
load_dotenv()

def get_random_destination_fn() -> str:
    """
    サイコロを3回振って、ランダムな旅行の目的地を決定します。
    
    Returns:
        str: 決定された目的地の情報（地域、詳細エリアなど）。
    """
    # 1から6の乱数を3回生成
    dice1 = random.randint(1, 6)
    dice2 = random.randint(1, 6)
    dice3 = random.randint(1, 6)
    
    try:
        # CSVファイルを読み込み
        # 相対パスで読み込むため、実行ディレクトリに注意が必要
        df = pd.read_csv("table.csv")
        
        print(dice1, dice2, dice3)
        
        # 条件に合う行を抽出
        result = df[
            (df['area1'] == dice1) & 
            (df['area2'] == dice2) & 
            (df['area3'] == dice3)
        ]
        
        if result.empty:
            return f"サイコロの目: {dice1}, {dice2}, {dice3} - 該当する目的地が見つかりませんでした。"
            
        # 最初のマッチする行を取得
        destination = result.iloc[0]
        
        # 結果をフォーマット
        return (
            f"サイコロの目: {dice1}, {dice2}, {dice3}\n"
            f"地域: {destination['religion1']} {destination['religion2']} {destination['religion3']}\n"
        )
                
    except Exception as e:
        return f"目的地の決定中にエラーが発生しました: {str(e)}"

# ツール定義
get_random_destination = FunctionTool(func=get_random_destination_fn)

def create_agent():
    """Agentを定義して作成"""
    # 共通モデル設定
    model = Gemini(
        model_name="gemini-2.5-flash",  # 2025/11/21時点で最新版の利用可能なモデル名です。修正しないで。
        api_key=os.getenv("GOOGLE_API_KEY")
    )

    # 検索専用エージェント
    search_agent = Agent(
        name="search_agent",
        description="最新の観光情報、交通アクセス、天気などをインターネットで検索する必要がある場合に使用するエージェント。",
        model=model,
        tools=[google_search]
    )
    
    # 検索エージェントをツール化してメインエージェントから呼び出せるようにする
    # AgentToolを使用することで、エージェント呼び出しをツールとしてカプセル化
    search_agent_tool = AgentTool(agent=search_agent)

    # メインエージェント
    agent = Agent(
        name="travel_planner_agent",
        description="旅行計画をサポートするエージェント。サイコロでの目的地決定や、検索エージェントと連携してプランを作成します。",
        model=model,
        tools=[
            get_random_destination,
            search_agent_tool
        ]
    )
    return agent

@cl.on_chat_start
async def on_chat_start():
    """チャットセッション開始時の処理"""
    # Agentを作成
    agent = create_agent()
    
    # SessionServiceとRunnerを作成
    session_service = InMemorySessionService()
    app_name = "travel_planner_app"
    runner = Runner(agent=agent, app_name=app_name, session_service=session_service)
    
    # ChainlitのセッションIDをADKのセッションIDとして使用
    session_id = cl.user_session.get("id")
    user_id = "user" # 簡易的なユーザーID
    
    # ADKのセッションを作成
    await session_service.create_session(
        app_name=app_name,
        user_id=user_id,
        session_id=session_id
    )
    
    # Runnerと設定をセッションに保存
    cl.user_session.set("runner", runner)
    cl.user_session.set("adk_session_id", session_id)
    cl.user_session.set("adk_user_id", user_id)
    
    # 開始メッセージ
    await cl.Message(content="旅行計画エージェントへようこそ！旅行の計画をお手伝いします。").send()

@cl.on_message
async def on_message(message: cl.Message):
    """メッセージ受信時の処理"""
    runner = cl.user_session.get("runner")
    session_id = cl.user_session.get("adk_session_id")
    user_id = cl.user_session.get("adk_user_id")
    
    # ユーザー入力をContentオブジェクトに変換
    adk_message = types.Content(
        role="user",
        parts=[types.Part(text=message.content)]
    )
    
    # 空のメッセージを作成して送信準備
    msg = cl.Message(content="")
    await msg.send()
    
    # Runnerを実行してストリーミング応答を表示
    async for event in runner.run_async(user_id=user_id, session_id=session_id, new_message=adk_message):
        if hasattr(event, 'content') and event.content and event.content.parts:
            for part in event.content.parts:
                if part.text:
                    await msg.stream_token(part.text)
    
    # メッセージを確定
    await msg.update()
