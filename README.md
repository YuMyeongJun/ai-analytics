# AI Analytics MCP Server

SQL Server 데이터베이스의 스키마를 조회하고 쿼리를 생성/실행할 수 있는 MCP (Model Context Protocol) 서버입니다.

## 기능

- 📊 **데이터베이스 목록 조회**: 사용 가능한 모든 데이터베이스 목록 확인
- 📋 **테이블 목록 조회**: 지정된 데이터베이스의 테이블 목록 확인
- 📐 **테이블 스키마 조회**: 특정 테이블의 상세 스키마 정보 (컬럼, 데이터 타입, 제약조건 등)
- 📚 **전체 데이터베이스 스키마 조회**: 데이터베이스의 모든 테이블 스키마 정보
- 🔍 **쿼리 실행**: SELECT 쿼리 실행 및 결과 조회 (보안상 SELECT만 허용)

## 설치

### 1. 의존성 설치

```bash
# uv를 사용하는 경우 (권장)
uv pip install -e .

# 또는 pip를 사용하는 경우
pip install -e .
```

### 2. 환경 변수 설정

`.env` 파일을 생성하거나 시스템 환경 변수로 다음 설정을 추가하세요:

```env
# SQL Server 연결 정보
DB_SERVER=172.17.6.64,1942
DB_DATABASE=your_database_name
DB_USERNAME=sa
DB_PASSWORD=your_password

# 또는 Windows 인증 사용 시
DB_SERVER=172.17.6.64,1942
DB_DATABASE=your_database_name
DB_USE_WINDOWS_AUTH=true
# DB_PORT=1433  # 선택사항
```

### 3. Cursor MCP 설정

`C:\Users\[username]\.cursor\mcp.json` 파일에 다음을 추가:

```json
{
  "mcpServers": {
    "ai-analytics-db": {
      "command": "uv",
      "args": [
        "--directory",
        "C:\\Users\\y1207c\\GitHub\\ai-analytics",
        "run",
        "python",
        "-m",
        "src.server"
      ],
      "env": {
        "DB_SERVER": "172.17.6.64,1942",
        "DB_DATABASE": "your_database_name",
        "DB_USERNAME": "sa",
        "DB_PASSWORD": "your_password",
        "DB_USE_WINDOWS_AUTH": "false",
        "PYTHONIOENCODING": "utf-8"
      }
    }
  }
}
```

또는 Windows 인증 사용 시:

```json
{
  "mcpServers": {
    "ai-analytics-db": {
      "command": "uv",
      "args": [
        "--directory",
        "C:\\Users\\y1207c\\GitHub\\ai-analytics",
        "run",
        "python",
        "-m",
        "src.server"
      ],
      "env": {
        "DB_SERVER": "172.17.6.64,1942",
        "DB_DATABASE": "your_database_name",
        "DB_USE_WINDOWS_AUTH": "true",
        "PYTHONIOENCODING": "utf-8"
      }
    }
  }
}
```

### 4. Cursor 재시작

설정을 적용하려면 Cursor를 재시작하세요.

## 사용 방법

Cursor의 Composer-Agent나 Chat에서 다음과 같이 요청할 수 있습니다:

### 데이터베이스 목록 조회

```
사용 가능한 데이터베이스 목록을 보여줘
```

### 테이블 목록 조회

```
[데이터베이스명] 데이터베이스의 테이블 목록을 보여줘
```

### 테이블 스키마 조회

```
[테이블명] 테이블의 스키마 정보를 알려줘
```

### 전체 데이터베이스 스키마 조회

```
[데이터베이스명] 데이터베이스의 전체 스키마를 보여줘
```

### 쿼리 생성 및 실행

```
[데이터베이스명] 데이터베이스의 스키마를 보고, [요구사항]에 맞는 SQL 쿼리를 생성해줘
예: "Sales 데이터베이스의 스키마를 보고, 2024년 매출 상위 10개 고객을 조회하는 쿼리를 생성해줘"
```

## 주의사항

- **보안**: 현재는 SELECT 쿼리만 실행 가능합니다. INSERT, UPDATE, DELETE는 보안상 차단됩니다.
- **ODBC 드라이버**: SQL Server 연결을 위해 "ODBC Driver 17 for SQL Server" 또는 "ODBC Driver 18 for SQL Server"가 필요합니다.
- **폐쇄망 환경**: 폐쇄망 환경에서는 SSH 터널링이나 프록시를 통해 접근해야 할 수 있습니다.

## 요구사항

- Python 3.10 이상
- ODBC Driver 17 for SQL Server (또는 18)
- `pyodbc` 패키지
- `mcp` 패키지

## 개발

```bash
# 개발 모드로 설치
uv pip install -e ".[dev]"

# 서버 직접 실행 (테스트용)
python -m src.server
```

## 라이선스

MIT
