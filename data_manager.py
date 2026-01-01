# data_manager.py
"""
Sistema de gestión dual de datos:
- CSV operacional (5 días) para el bot
- CSV histórico mensual para análisis
"""
import pandas as pd
import os
from datetime import datetime, timedelta
from pathlib import Path


class DataManager:
    """Gestiona archivos CSV operacionales e históricos"""
    
    def __init__(self, base_dir: str = "data"):
        self.base_dir = Path(base_dir)
        self.base_dir.mkdir(exist_ok=True)
        
        # Archivos
        self.operational_file = self.base_dir / "btc_data_operational.csv"
        self.historical_dir = self.base_dir / "historical"
        self.historical_dir.mkdir(exist_ok=True)
        
    def get_operational_file(self) -> str:
        """Retorna path del CSV operacional"""
        return str(self.operational_file)
    
    def get_historical_file(self, year: int = None, month: int = None) -> str:
        """
        Retorna path del CSV histórico para un mes específico
        
        Args:
            year: Año (default: actual)
            month: Mes (default: actual)
        
        Returns:
            Path del archivo histórico
        """
        if year is None or month is None:
            now = datetime.now()
            year = year or now.year
            month = month or now.month
        
        filename = f"btc_data_{year}_{month:02d}.csv"
        return str(self.historical_dir / filename)
    
    def archive_old_data(self, days_to_keep: int = 5):
        """
        Archiva datos antiguos al CSV mensual y limpia el operacional
        
        Args:
            days_to_keep: Días a mantener en CSV operacional
        """
        print(f"\n📦 ARCHIVANDO DATOS ANTIGUOS")
        print(f"=" * 60)
        
        # Leer CSV operacional
        if not self.operational_file.exists():
            print("⚠️ No hay CSV operacional")
            return
        
        df = pd.read_csv(self.operational_file)
        df['timestamp'] = pd.to_datetime(df['timestamp'])
        
        print(f"📊 Datos operacionales: {len(df)} filas")
        
        # Calcular fecha límite
        cutoff_date = datetime.now() - timedelta(days=days_to_keep)
        print(f"📅 Manteniendo datos desde: {cutoff_date.strftime('%Y-%m-%d %H:%M')}")
        
        # Separar datos antiguos y recientes
        df_old = df[df['timestamp'] < cutoff_date].copy()
        df_recent = df[df['timestamp'] >= cutoff_date].copy()
        
        print(f"📤 Datos a archivar: {len(df_old)} filas")
        print(f"📥 Datos a mantener: {len(df_recent)} filas")
        
        if len(df_old) == 0:
            print("✅ No hay datos antiguos para archivar")
            return
        
        # Agrupar datos antiguos por mes y archivar
        df_old['year'] = df_old['timestamp'].dt.year
        df_old['month'] = df_old['timestamp'].dt.month
        
        for (year, month), group in df_old.groupby(['year', 'month']):
            historical_file = self.get_historical_file(year, month)
            
            # Si ya existe el archivo, cargar y concatenar
            if os.path.exists(historical_file):
                df_existing = pd.read_csv(historical_file)
                df_existing['timestamp'] = pd.to_datetime(df_existing['timestamp'])
                
                # Concatenar y eliminar duplicados
                df_combined = pd.concat([df_existing, group], ignore_index=True)
                df_combined = df_combined.drop_duplicates(subset=['timestamp'], keep='last')
                df_combined = df_combined.sort_values('timestamp')
                
                print(f"   📝 Actualizando {year}-{month:02d}: +{len(group)} filas (total: {len(df_combined)})")
            else:
                df_combined = group.sort_values('timestamp')
                print(f"   📝 Creando {year}-{month:02d}: {len(group)} filas")
            
            # Guardar
            df_combined.to_csv(historical_file, index=False)
        
        # Actualizar CSV operacional (solo datos recientes)
        df_recent = df_recent.sort_values('timestamp').reset_index(drop=True)
        df_recent.to_csv(self.operational_file, index=False)
        
        print(f"✅ Archivado completado")
        print(f"📊 CSV operacional: {len(df_recent)} filas")
        print(f"=" * 60)
    
    def get_historical_data(self, start_date: datetime, end_date: datetime) -> pd.DataFrame:
        """
        Obtiene datos históricos en un rango de fechas
        
        Args:
            start_date: Fecha inicio
            end_date: Fecha fin
        
        Returns:
            DataFrame con datos del rango
        """
        # Determinar qué meses necesitamos
        current_date = start_date.replace(day=1)
        end_month = end_date.replace(day=1)
        
        dfs = []
        
        while current_date <= end_month:
            historical_file = self.get_historical_file(current_date.year, current_date.month)
            
            if os.path.exists(historical_file):
                df_month = pd.read_csv(historical_file)
                df_month['timestamp'] = pd.to_datetime(df_month['timestamp'])
                
                # Filtrar por rango
                df_month = df_month[
                    (df_month['timestamp'] >= start_date) & 
                    (df_month['timestamp'] <= end_date)
                ]
                
                if len(df_month) > 0:
                    dfs.append(df_month)
            
            # Siguiente mes
            if current_date.month == 12:
                current_date = current_date.replace(year=current_date.year + 1, month=1)
            else:
                current_date = current_date.replace(month=current_date.month + 1)
        
        # Combinar todo
        if dfs:
            df_combined = pd.concat(dfs, ignore_index=True)
            df_combined = df_combined.sort_values('timestamp').reset_index(drop=True)
            return df_combined
        
        return pd.DataFrame()
    
    def get_storage_stats(self) -> dict:
        """Retorna estadísticas de almacenamiento"""
        stats = {
            'operational_file': str(self.operational_file),
            'operational_size_mb': 0,
            'operational_rows': 0,
            'historical_files': [],
            'total_historical_size_mb': 0,
            'total_historical_rows': 0
        }
        
        # Stats operacional
        if self.operational_file.exists():
            stats['operational_size_mb'] = self.operational_file.stat().st_size / (1024 * 1024)
            df = pd.read_csv(self.operational_file)
            stats['operational_rows'] = len(df)
        
        # Stats histórico
        for file in self.historical_dir.glob("*.csv"):
            size_mb = file.stat().st_size / (1024 * 1024)
            df = pd.read_csv(file)
            
            stats['historical_files'].append({
                'file': file.name,
                'size_mb': size_mb,
                'rows': len(df),
                'date_range': f"{df['timestamp'].min()} → {df['timestamp'].max()}"
            })
            
            stats['total_historical_size_mb'] += size_mb
            stats['total_historical_rows'] += len(df)
        
        return stats


# =====================================================
# EJEMPLO DE USO
# =====================================================

if __name__ == "__main__":
    manager = DataManager()
    
    # Archivar datos antiguos (mantener solo 5 días)
    manager.archive_old_data(days_to_keep=5)
    
    # Obtener datos de un mes específico
    start = datetime(2025, 12, 1)
    end = datetime(2025, 12, 31)
    df_december = manager.get_historical_data(start, end)
    print(f"\nDatos de diciembre 2025: {len(df_december)} filas")
    
    # Ver estadísticas
    stats = manager.get_storage_stats()
    print(f"\n📊 ESTADÍSTICAS DE ALMACENAMIENTO:")
    print(f"Operacional: {stats['operational_rows']} filas, {stats['operational_size_mb']:.2f} MB")
    print(f"Histórico: {stats['total_historical_rows']} filas, {stats['total_historical_size_mb']:.2f} MB")
    print(f"Archivos históricos: {len(stats['historical_files'])}")