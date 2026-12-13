import os
DATABASE_URL = os.getenv("DATABASE_URL", "mysql+pymysql://root:@127.0.0.1:3306/impression_fashion")
JWT_SECRET = os.getenv("JWT_SECRET", "dev-secret-change-me")
