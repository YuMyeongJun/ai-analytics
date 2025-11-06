#!/usr/bin/env python3
"""AI Analytics MCP Server - DB Schema Query and Query Generation"""
import asyncio
import json
import os
import sys
from typing import Any, Sequence, Optional
from mcp.server import Server
from mcp.server.stdio import stdio_server
from mcp.types import Tool, TextContent, ImageContent, EmbeddedResource
from dotenv import load_dotenv

from .db_connector import DBConnector

# 환경 변수 로드
load_dotenv()

# 서버 인스턴스 생성
server = Server("ai-analytics-db")

# 전역 DB 연결 객체
db_connector: Optional[DBConnector] = None


def initialize_db_connection():
    """환경 변수에서 DB 연결 정보를 읽어 연결 초기화"""
    global db_connector
    
    server = os.getenv("DB_SERVER", "")
    database = os.getenv("DB_DATABASE", "")
    username = os.getenv("DB_USERNAME")
    password = os.getenv("DB_PASSWORD")
    use_windows_auth = os.getenv("DB_USE_WINDOWS_AUTH", "false").lower() == "true"
    port = os.getenv("DB_PORT")
    
    if not server:
        raise ValueError("DB_SERVER 환경 변수가 필요합니다")
    
    db_connector = DBConnector(
        server=server,
        database=database,
        username=username,
        password=password,
        use_windows_auth=use_windows_auth,
        port=int(port) if port else None
    )
    
    try:
        db_connector.connect()
        return True
    except Exception as e:
        raise ConnectionError(f"데이터베이스 연결 실패: {str(e)}")


@server.list_tools()
async def list_tools() -> list[Tool]:
    """사용 가능한 도구 목록 반환"""
    return [
        Tool(
            name="list_databases",
            description="사용 가능한 데이터베이스 목록을 조회합니다.",
            inputSchema={
                "type": "object",
                "properties": {},
                "required": []
            }
        ),
        Tool(
            name="list_tables",
            description="지정된 데이터베이스의 테이블 목록을 조회합니다.",
            inputSchema={
                "type": "object",
                "properties": {
                    "database": {
                        "type": "string",
                        "description": "데이터베이스 이름 (선택사항, 기본값은 연결 시 설정한 데이터베이스)"
                    }
                },
                "required": []
            }
        ),
        Tool(
            name="get_table_schema",
            description="특정 테이블의 상세 스키마 정보를 조회합니다 (컬럼, 데이터 타입, 제약조건 등).",
            inputSchema={
                "type": "object",
                "properties": {
                    "table_name": {
                        "type": "string",
                        "description": "테이블 이름"
                    },
                    "schema": {
                        "type": "string",
                        "description": "스키마 이름 (기본값: dbo)"
                    },
                    "database": {
                        "type": "string",
                        "description": "데이터베이스 이름 (선택사항)"
                    }
                },
                "required": ["table_name"]
            }
        ),
        Tool(
            name="get_database_schema",
            description="전체 데이터베이스의 스키마 정보를 조회합니다 (모든 테이블의 스키마 포함).",
            inputSchema={
                "type": "object",
                "properties": {
                    "database": {
                        "type": "string",
                        "description": "데이터베이스 이름 (선택사항, 기본값은 연결 시 설정한 데이터베이스)"
                    }
                },
                "required": []
            }
        ),
        Tool(
            name="execute_query",
            description="SELECT 쿼리를 실행하고 결과를 반환합니다. (보안상 SELECT만 허용)",
            inputSchema={
                "type": "object",
                "properties": {
                    "query": {
                        "type": "string",
                        "description": "실행할 SELECT 쿼리"
                    }
                },
                "required": ["query"]
            }
        )
    ]


@server.call_tool()
async def call_tool(name: str, arguments: dict) -> Sequence[TextContent]:
    """도구 실행"""
    global db_connector
    
    if db_connector is None:
        try:
            initialize_db_connection()
        except Exception as e:
            return [TextContent(
                type="text",
                text=f"❌ 데이터베이스 연결 실패: {str(e)}\n\n환경 변수를 확인해주세요: DB_SERVER, DB_DATABASE, DB_USERNAME, DB_PASSWORD (또는 DB_USE_WINDOWS_AUTH=true)"
            )]
    
    try:
        if name == "list_databases":
            databases = db_connector.get_databases()
            result = f"📊 사용 가능한 데이터베이스 목록:\n\n" + "\n".join(f"- {db}" for db in databases)
            return [TextContent(type="text", text=result)]
        
        elif name == "list_tables":
            database = arguments.get("database")
            tables = db_connector.get_tables(database)
            
            if not tables:
                return [TextContent(
                    type="text",
                    text=f"📋 {database or '현재 데이터베이스'}에 테이블이 없습니다."
                )]
            
            result = f"📋 테이블 목록 ({database or '현재 데이터베이스'}):\n\n"
            current_schema = None
            for table in tables:
                if table["schema"] != current_schema:
                    current_schema = table["schema"]
                    result += f"\n[{current_schema}]\n"
                result += f"  - {table['name']} ({table['type']})\n"
            
            return [TextContent(type="text", text=result)]
        
        elif name == "get_table_schema":
            table_name = arguments.get("table_name")
            schema = arguments.get("schema", "dbo")
            database = arguments.get("database")
            
            table_info = db_connector.get_table_schema(table_name, schema, database)
            
            result = f"📐 테이블 스키마: {schema}.{table_name}\n"
            result += f"데이터베이스: {table_info['database']}\n\n"
            result += "컬럼 정보:\n"
            result += "-" * 80 + "\n"
            
            for col in table_info["columns"]:
                result += f"  • {col['name']}\n"
                result += f"    타입: {col['data_type']}"
                if col['max_length']:
                    result += f"({col['max_length']})"
                elif col['precision']:
                    result += f"({col['precision']}"
                    if col['scale']:
                        result += f",{col['scale']}"
                    result += ")"
                result += "\n"
                result += f"    NULL 허용: {'예' if col['is_nullable'] == 'YES' else '아니오'}\n"
                if col['is_primary_key']:
                    result += f"    🔑 PRIMARY KEY\n"
                if col['is_foreign_key']:
                    result += f"    🔗 FOREIGN KEY\n"
                if col['default']:
                    result += f"    기본값: {col['default']}\n"
                result += "\n"
            
            if table_info["foreign_keys"]:
                result += "\n외래 키 관계:\n"
                result += "-" * 80 + "\n"
                for fk in table_info["foreign_keys"]:
                    result += f"  {fk['column']} → {fk['referenced_schema']}.{fk['referenced_table']}.{fk['referenced_column']}\n"
            
            return [TextContent(type="text", text=result)]
        
        elif name == "get_database_schema":
            database = arguments.get("database")
            schema_info = db_connector.get_database_schema(database)
            
            result = f"📚 데이터베이스 스키마: {schema_info['database']}\n"
            result += f"총 {len(schema_info['tables'])}개 테이블\n\n"
            result += "=" * 80 + "\n\n"
            
            for table in schema_info["tables"]:
                result += f"테이블: {table['schema']}.{table['table']}\n"
                result += "-" * 80 + "\n"
                result += "컬럼:\n"
                
                for col in table["columns"]:
                    pk_marker = "🔑" if col['is_primary_key'] else "  "
                    fk_marker = "🔗" if col['is_foreign_key'] else ""
                    result += f"  {pk_marker} {fk_marker} {col['name']}: {col['data_type']}"
                    if col['max_length']:
                        result += f"({col['max_length']})"
                    result += f" {'NULL' if col['is_nullable'] == 'YES' else 'NOT NULL'}\n"
                
                if table["foreign_keys"]:
                    result += "\n외래 키:\n"
                    for fk in table["foreign_keys"]:
                        result += f"  {fk['column']} → {fk['referenced_schema']}.{fk['referenced_table']}.{fk['referenced_column']}\n"
                
                result += "\n" + "=" * 80 + "\n\n"
            
            return [TextContent(type="text", text=result)]
        
        elif name == "execute_query":
            query = arguments.get("query", "").strip()
            
            if not query:
                return [TextContent(type="text", text="❌ 쿼리가 비어있습니다.")]
            
            query_result = db_connector.execute_query(query)
            
            result = f"✅ 쿼리 실행 완료\n"
            result += f"결과 행 수: {query_result['row_count']}\n\n"
            
            if query_result['row_count'] > 0:
                # 컬럼 헤더
                result += " | ".join(query_result['columns']) + "\n"
                result += "-" * (len(" | ".join(query_result['columns']))) + "\n"
                
                # 데이터 (최대 100행까지만 표시)
                max_rows = min(100, query_result['row_count'])
                for i, row in enumerate(query_result['rows'][:max_rows]):
                    values = [str(row.get(col, '')) for col in query_result['columns']]
                    result += " | ".join(values) + "\n"
                
                if query_result['row_count'] > 100:
                    result += f"\n... (총 {query_result['row_count']}행 중 100행만 표시)"
            else:
                result += "결과가 없습니다."
            
            return [TextContent(type="text", text=result)]
        
        else:
            return [TextContent(
                type="text",
                text=f"❌ 알 수 없는 도구: {name}"
            )]
    
    except Exception as e:
        return [TextContent(
            type="text",
            text=f"❌ 오류 발생: {str(e)}"
        )]


async def main():
    """서버 실행"""
    # 환경 변수에서 DB 연결 정보 확인
    try:
        initialize_db_connection()
        print("✅ 데이터베이스 연결 성공", file=sys.stderr)
    except Exception as e:
        print(f"⚠️ 데이터베이스 연결 실패 (도구 사용 시 자동 재연결 시도): {str(e)}", file=sys.stderr)
        print("환경 변수를 확인해주세요: DB_SERVER, DB_DATABASE, DB_USERNAME, DB_PASSWORD (또는 DB_USE_WINDOWS_AUTH=true)", file=sys.stderr)
    
    async with stdio_server() as (read_stream, write_stream):
        await server.run(
            read_stream,
            write_stream,
            server.create_initialization_options()
        )


if __name__ == "__main__":
    asyncio.run(main())

