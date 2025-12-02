import os
import mysql.connector

# Kết nối MySQL
conn = mysql.connector.connect(
    host='localhost',
    user='root',
    password='123456',
    database='smartcity1',
    allow_local_infile=True
)
cursor = conn.cursor()

cursor.execute("""
    LOAD DATA LOCAL INFILE 'D:/Person Search/DATN_NguyenCongTrinhDo_20203676_Code/DATN/backend/app/database/nhandangphuongtien.csv'
    INTO TABLE nhandangphuongtien
    FIELDS TERMINATED BY ','
    ENCLOSED BY '"'
    LINES TERMINATED BY '\n'
    IGNORE 1 ROWS;
""")
conn.commit()

cursor.execute("""
    LOAD DATA LOCAL INFILE 'D:/Person Search/DATN_NguyenCongTrinhDo_20203676_Code/DATN/backend/app/database/phathienvipham.csv'
    INTO TABLE phathienvipham
    FIELDS TERMINATED BY ','
    ENCLOSED BY '"'
    LINES TERMINATED BY '\n'
    IGNORE 1 ROWS;
""")
conn.commit()


# # Thư mục chứa các file CSV
folder_path = 'D:/Person Search/DATN_NguyenCongTrinhDo_20203676_Code/DATN/backend/app/database'

# # Duyệt qua tất cả file CSV trong thư mục
for file in os.listdir(folder_path):
    if file.endswith('.csv'):
        file_path = os.path.join(folder_path, file)
        table_name = os.path.splitext(file)[0]  # Tên bảng = tên file (không có .csv)

        print(f"📥 Importing '{file}' into table `{table_name}`...")

        try:
            sql = f"""
            LOAD DATA LOCAL INFILE '{file_path}'
            INTO TABLE `{table_name}`
            FIELDS TERMINATED BY ',' ENCLOSED BY '"'
            LINES TERMINATED BY '\\n'
            IGNORE 1 ROWS;
           """
            cursor.execute(sql)
            conn.commit()
            print(f"✅ Imported into `{table_name}`")
        except mysql.connector.Error as e:
            print(f"❌ Error importing '{file}': {e}")

cursor.close()
conn.close()
