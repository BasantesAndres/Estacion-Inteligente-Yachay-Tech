from db import import_csv, CSV_PATH
if __name__=='__main__':
    print(f'Importados {import_csv()} registros desde {CSV_PATH.name}')
