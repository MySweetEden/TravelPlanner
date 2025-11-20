import os
import asyncio
from google.adk.agents import Agent
from google.adk.runners import Runner
from google.adk.models import Gemini
from google.adk.tools import google_search
from google.adk.sessions import InMemorySessionService
from google.genai import types

from dotenv import load_dotenv
load_dotenv()

def create_agent():
    """Agentを定義して作成"""
    agent = Agent(
        name="travel_planner_agent",
        description="旅行計画をサポートするエージェント。目的地の提案、日程調整、予算管理などをお手伝いします。",
        model=Gemini(
            model_name="gemini-2.5-flash",  # 2025/11/21時点で最新版の利用可能なモデル名です。修正しないで。
            api_key=os.getenv("GOOGLE_API_KEY")
        ),
        tools=[google_search]
    )
    return agent


async def chat_loop(runner: Runner):
    """対話ループを実装"""
    print("旅行計画エージェントが起動しました！")
    print("チャットを開始します。終了するには 'exit' または 'quit' と入力してください。\n")
    
    while True:
        try:
            # 入力を待機
            user_input = input("あなた: ")
            
            if user_input.lower() in ["exit", "quit", "終了"]:
                print("\nチャットを終了します。ありがとうございました！")
                break
            
            if not user_input.strip():
                continue
            
            # ユーザー入力をContentオブジェクトに変換
            message = types.Content(
                role="user",
                parts=[types.Part(text=user_input)]
            )
            
            # Runnerを通じてエージェントにメッセージを送信
            # user_idとsession_idはセッション管理に使用されます
            print("\nエージェント: ", end="", flush=True)
            
            # ストリーミングではなく、全イベントをリストとして取得して待機
            events = [e async for e in runner.run_async(user_id="user_1", session_id="session_1", new_message=message)]
            
            # イベントからテキストコンテンツを抽出して結合
            response_text = "".join(
                part.text 
                for event in events 
                if hasattr(event, 'content') and event.content and event.content.parts 
                for part in event.content.parts 
                if part.text
            )
            
            print(response_text)
            
            print("\n")

            
        except KeyboardInterrupt:
            print("\n\nチャットを終了します。")
            break
        except Exception as e:
            print(f"\nエラーが発生しました: {e}\n")


async def main():
    # APIキーの確認
    api_key = os.getenv("GOOGLE_API_KEY")
    if not api_key:
        print("エラー: GOOGLE_API_KEY環境変数が設定されていません。")
        print("以下のコマンドで設定してください:")
        print("export GOOGLE_API_KEY='your-api-key'")
        return
    
    # Agentを作成
    agent = create_agent()
    
    # SessionServiceとRunnerを作成
    session_service = InMemorySessionService()
    app_name = "travel_planner_app"
    runner = Runner(agent=agent, app_name=app_name, session_service=session_service)
    
    # セッションを作成
    # エラー回避のため、明示的にセッションを作成します
    await session_service.create_session(
        app_name=app_name,
        user_id="user_1",
        session_id="session_1"
    )
    
    # チャットループを開始
    await chat_loop(runner)


if __name__ == "__main__":
    asyncio.run(main())
