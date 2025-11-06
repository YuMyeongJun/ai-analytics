"""Database connector for SQL Server"""
import pyodbc
from typing import Optional, Dict, List, Any
import os


class DBConnector:
    """SQL Server 데이터베이스 연결 및 스키마 조회 클래스"""
    
    def __init__(
        self,
        server: str,
        database: str = "",
        username: Optional[str] = None,
        password: Optional[str] = None,
        use_windows_auth: bool = False,
        port: Optional[int] = None
    ):
        self.server = server
        self.database = database
        self.username = username
        self.password = password
        self.use_windows_auth = use_windows_auth
        self.port = port
        self.connection: Optional[pyodbc.Connection] = None
        
    def _build_connection_string(self) -> str:
        """연결 문자열 생성"""
        if self.port:
            server_str = f"{self.server},{self.port}"
        else:
            server_str = self.server
            
        conn_str = f"DRIVER={{ODBC Driver 17 for SQL Server}};SERVER={server_str};"
        
        if self.database:
            conn_str += f"DATABASE={self.database};"
        
        if self.use_windows_auth:
            conn_str += "Trusted_Connection=yes;"
        else:
            if self.username and self.password:
                conn_str += f"UID={self.username};PWD={self.password};"
            else:
                raise ValueError("Username and password are required when not using Windows authentication")
        
        conn_str += "TrustServerCertificate=yes;"
        return conn_str
    
    def connect(self) -> bool:
        """데이터베이스 연결"""
        try:
            conn_str = self._build_connection_string()
            self.connection = pyodbc.connect(conn_str, timeout=10)
            return True
        except Exception as e:
            raise ConnectionError(f"데이터베이스 연결 실패: {str(e)}")
    
    def disconnect(self):
        """데이터베이스 연결 종료"""
        if self.connection:
            self.connection.close()
            self.connection = None
    
    def get_databases(self) -> List[str]:
        """사용 가능한 데이터베이스 목록 조회"""
        if not self.connection:
            self.connect()
        
        cursor = self.connection.cursor()
        cursor.execute("""
            SELECT name 
            FROM sys.databases 
            WHERE state_desc = 'ONLINE'
            ORDER BY name
        """)
        return [row[0] for row in cursor.fetchall()]
    
    def get_tables(self, database: Optional[str] = None) -> List[Dict[str, Any]]:
        """테이블 목록 조회"""
        if not self.connection:
            self.connect()
        
        db_name = database or self.database
        if not db_name:
            raise ValueError("데이터베이스 이름이 필요합니다")
        
        cursor = self.connection.cursor()
        query = """
            SELECT 
                TABLE_SCHEMA,
                TABLE_NAME,
                TABLE_TYPE
            FROM INFORMATION_SCHEMA.TABLES
            WHERE TABLE_CATALOG = ?
            ORDER BY TABLE_SCHEMA, TABLE_NAME
        """
        cursor.execute(query, (db_name,))
        
        return [
            {
                "schema": row[0],
                "name": row[1],
                "type": row[2]
            }
            for row in cursor.fetchall()
        ]
    
    def get_table_schema(self, table_name: str, schema: str = "dbo", database: Optional[str] = None) -> Dict[str, Any]:
        """테이블 스키마 상세 정보 조회"""
        if not self.connection:
            self.connect()
        
        db_name = database or self.database
        if not db_name:
            raise ValueError("데이터베이스 이름이 필요합니다")
        
        cursor = self.connection.cursor()
        
        # 컬럼 정보 조회
        query = """
            SELECT 
                c.COLUMN_NAME,
                c.DATA_TYPE,
                c.CHARACTER_MAXIMUM_LENGTH,
                c.NUMERIC_PRECISION,
                c.NUMERIC_SCALE,
                c.IS_NULLABLE,
                c.COLUMN_DEFAULT,
                CASE 
                    WHEN pk.COLUMN_NAME IS NOT NULL THEN 'YES'
                    ELSE 'NO'
                END AS IS_PRIMARY_KEY,
                CASE 
                    WHEN fk.COLUMN_NAME IS NOT NULL THEN 'YES'
                    ELSE 'NO'
                END AS IS_FOREIGN_KEY
            FROM INFORMATION_SCHEMA.COLUMNS c
            LEFT JOIN (
                SELECT ku.TABLE_SCHEMA, ku.TABLE_NAME, ku.COLUMN_NAME
                FROM INFORMATION_SCHEMA.TABLE_CONSTRAINTS tc
                INNER JOIN INFORMATION_SCHEMA.KEY_COLUMN_USAGE ku
                    ON tc.CONSTRAINT_NAME = ku.CONSTRAINT_NAME
                WHERE tc.CONSTRAINT_TYPE = 'PRIMARY KEY'
            ) pk ON c.TABLE_SCHEMA = pk.TABLE_SCHEMA 
                AND c.TABLE_NAME = pk.TABLE_NAME 
                AND c.COLUMN_NAME = pk.COLUMN_NAME
            LEFT JOIN (
                SELECT ku.TABLE_SCHEMA, ku.TABLE_NAME, ku.COLUMN_NAME
                FROM INFORMATION_SCHEMA.TABLE_CONSTRAINTS tc
                INNER JOIN INFORMATION_SCHEMA.KEY_COLUMN_USAGE ku
                    ON tc.CONSTRAINT_NAME = ku.CONSTRAINT_NAME
                WHERE tc.CONSTRAINT_TYPE = 'FOREIGN KEY'
            ) fk ON c.TABLE_SCHEMA = fk.TABLE_SCHEMA 
                AND c.TABLE_NAME = fk.TABLE_NAME 
                AND c.COLUMN_NAME = fk.COLUMN_NAME
            WHERE c.TABLE_CATALOG = ?
                AND c.TABLE_SCHEMA = ?
                AND c.TABLE_NAME = ?
            ORDER BY c.ORDINAL_POSITION
        """
        
        cursor.execute(query, (db_name, schema, table_name))
        columns = []
        
        for row in cursor.fetchall():
            col_info = {
                "name": row[0],
                "data_type": row[1],
                "max_length": row[2],
                "precision": row[3],
                "scale": row[4],
                "is_nullable": row[5],
                "default": row[6],
                "is_primary_key": row[7] == "YES",
                "is_foreign_key": row[8] == "YES"
            }
            columns.append(col_info)
        
        # 외래 키 관계 조회
        fk_query = """
            SELECT
                kcu.COLUMN_NAME,
                ccu.TABLE_SCHEMA AS REFERENCED_SCHEMA,
                ccu.TABLE_NAME AS REFERENCED_TABLE,
                ccu.COLUMN_NAME AS REFERENCED_COLUMN
            FROM INFORMATION_SCHEMA.REFERENTIAL_CONSTRAINTS rc
            INNER JOIN INFORMATION_SCHEMA.KEY_COLUMN_USAGE kcu
                ON rc.CONSTRAINT_NAME = kcu.CONSTRAINT_NAME
            INNER JOIN INFORMATION_SCHEMA.KEY_COLUMN_USAGE ccu
                ON rc.UNIQUE_CONSTRAINT_NAME = ccu.CONSTRAINT_NAME
            WHERE kcu.TABLE_CATALOG = ?
                AND kcu.TABLE_SCHEMA = ?
                AND kcu.TABLE_NAME = ?
        """
        
        cursor.execute(fk_query, (db_name, schema, table_name))
        foreign_keys = []
        for row in cursor.fetchall():
            foreign_keys.append({
                "column": row[0],
                "referenced_schema": row[1],
                "referenced_table": row[2],
                "referenced_column": row[3]
            })
        
        return {
            "database": db_name,
            "schema": schema,
            "table": table_name,
            "columns": columns,
            "foreign_keys": foreign_keys
        }
    
    def get_database_schema(self, database: Optional[str] = None) -> Dict[str, Any]:
        """전체 데이터베이스 스키마 정보 조회"""
        if not self.connection:
            self.connect()
        
        db_name = database or self.database
        if not db_name:
            raise ValueError("데이터베이스 이름이 필요합니다")
        
        tables = self.get_tables(db_name)
        schema_info = {
            "database": db_name,
            "tables": []
        }
        
        for table in tables:
            if table["type"] == "BASE TABLE":  # 뷰는 제외
                table_schema = self.get_table_schema(
                    table["name"],
                    table["schema"],
                    db_name
                )
                schema_info["tables"].append(table_schema)
        
        return schema_info
    
    def execute_query(self, query: str) -> Dict[str, Any]:
        """쿼리 실행 (SELECT만 허용)"""
        if not self.connection:
            self.connect()
        
        # 보안을 위해 SELECT만 허용
        query_upper = query.strip().upper()
        if not query_upper.startswith("SELECT"):
            raise ValueError("SELECT 쿼리만 실행 가능합니다")
        
        cursor = self.connection.cursor()
        try:
            cursor.execute(query)
            
            # 결과 가져오기
            columns = [desc[0] for desc in cursor.description] if cursor.description else []
            rows = cursor.fetchall()
            
            # 결과를 딕셔너리 리스트로 변환
            results = []
            for row in rows:
                results.append(dict(zip(columns, row)))
            
            return {
                "columns": columns,
                "rows": results,
                "row_count": len(results)
            }
        except Exception as e:
            raise ValueError(f"쿼리 실행 실패: {str(e)}")
        finally:
            cursor.close()

