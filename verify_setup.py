#!/usr/bin/env python3
# verify_ml_setup.py
"""
Script de verificación rápida de ML setup
"""
import os
import sys

print("="*60)
print("🔍 VERIFICACIÓN ML SETUP")
print("="*60)

# 1. Importar config
try:
    import config
    print("\n✅ Config importado correctamente")
except Exception as e:
    print(f"\n❌ Error importando config: {e}")
    sys.exit(1)

# 2. Verificar variables
print("\n📋 CONFIGURACIÓN:")
print(f"   USE_ML: {config.USE_ML}")
print(f"   ML_MODEL_LONG_PATH: {config.ML_MODEL_LONG_PATH}")
print(f"   ML_MODEL_SHORT_PATH: {config.ML_MODEL_SHORT_PATH}")

# 3. Verificar archivos
print("\n📁 VERIFICACIÓN DE ARCHIVOS:")
long_exists = os.path.exists(config.ML_MODEL_LONG_PATH)
short_exists = os.path.exists(config.ML_MODEL_SHORT_PATH)

print(f"   {'✅' if long_exists else '❌'} {config.ML_MODEL_LONG_PATH}")
print(f"   {'✅' if short_exists else '❌'} {config.ML_MODEL_SHORT_PATH}")

if not long_exists or not short_exists:
    print("\n❌ PROBLEMA: Archivos no encontrados")
    print("\n💡 SOLUCIÓN:")
    print("   1. Verifica la ruta correcta de tus modelos:")
    print(f"      find . -name '*.pkl'")
    print("   2. Actualiza config.py con la ruta correcta")
    sys.exit(1)

# 4. Intentar cargar modelos
print("\n🔄 INTENTANDO CARGAR MODELOS:")
try:
    import joblib
    model_long = joblib.load(config.ML_MODEL_LONG_PATH)
    print(f"   ✅ Modelo LONG cargado correctamente")
    print(f"      Tipo: {type(model_long)}")
except Exception as e:
    print(f"   ❌ Error cargando modelo LONG: {e}")
    import traceback
    traceback.print_exc()
    sys.exit(1)

try:
    model_short = joblib.load(config.ML_MODEL_SHORT_PATH)
    print(f"   ✅ Modelo SHORT cargado correctamente")
    print(f"      Tipo: {type(model_short)}")
except Exception as e:
    print(f"   ❌ Error cargando modelo SHORT: {e}")
    import traceback
    traceback.print_exc()
    sys.exit(1)

# 5. Verificar MLPredictor
print("\n🧠 VERIFICANDO ML PREDICTOR:")
try:
    # Intentar importar
    from ml_predictor import MLPredictor
    print("   ✅ MLPredictor existe y se puede importar")
    
    # Intentar crear instancia
    try:
        predictor = MLPredictor()
        print("   ✅ MLPredictor se puede instanciar")
    except Exception as e:
        print(f"   ❌ Error al instanciar MLPredictor: {e}")
        import traceback
        traceback.print_exc()
except ImportError:
    print("   ❌ MLPredictor NO existe")
    print("\n💡 NECESITAS CREAR: ml_predictor.py")

# 6. Verificar LiveTrader
print("\n🤖 VERIFICANDO LIVE TRADER:")
try:
    from live_trader import LiveTrader
    print("   ✅ LiveTrader se puede importar")
    
    # Verificar si tiene ml_predictor
    import inspect
    source = inspect.getsource(LiveTrader.__init__)
    
    if 'ml_predictor' in source:
        print("   ✅ LiveTrader menciona ml_predictor en __init__")
        if 'MLPredictor()' in source:
            print("   ✅ LiveTrader instancia MLPredictor()")
        else:
            print("   ⚠️ LiveTrader menciona ml_predictor pero no lo instancia")
    else:
        print("   ❌ LiveTrader NO tiene inicialización de ml_predictor")
        print("\n💡 NECESITAS AGREGAR en LiveTrader.__init__():")
        print("""
        if config.USE_ML:
            from ml_predictor import MLPredictor
            self.ml_predictor = MLPredictor()
        else:
            self.ml_predictor = None
        """)
    
except Exception as e:
    print(f"   ❌ Error con LiveTrader: {e}")
    import traceback
    traceback.print_exc()

print("\n" + "="*60)
print("✅ VERIFICACIÓN COMPLETADA")
print("="*60)