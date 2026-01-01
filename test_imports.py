#!/usr/bin/env python3
# test_imports.py - Diagnostica qué import está fallando

import sys
import traceback

print("="*70)
print("🔍 DIAGNÓSTICO DE IMPORTS")
print("="*70)
print()

# Test 1: Imports básicos
print("1. Probando imports básicos...")
try:
    import discord
    print("   ✅ discord")
except Exception as e:
    print(f"   ❌ discord: {e}")
    sys.exit(1)

try:
    from discord.ext import commands, tasks
    print("   ✅ discord.ext.commands")
    print("   ✅ discord.ext.tasks")
except Exception as e:
    print(f"   ❌ discord.ext: {e}")
    sys.exit(1)

try:
    import pandas as pd
    print("   ✅ pandas")
except Exception as e:
    print(f"   ❌ pandas: {e}")

print()

# Test 2: Imports del proyecto
print("2. Probando imports del proyecto...")

try:
    import config
    print("   ✅ config")
    print(f"      - DISCORD_TOKEN: {'configurado' if config.DISCORD_TOKEN else 'NO configurado'}")
    print(f"      - DISCORD_CHANNEL_ID: {config.DISCORD_CHANNEL_ID}")
except Exception as e:
    print(f"   ❌ config: {e}")
    traceback.print_exc()

try:
    from state_manager import TradingStateManager
    print("   ✅ state_manager")
except Exception as e:
    print(f"   ❌ state_manager: {e}")
    traceback.print_exc()

try:
    from live_trader import LiveTrader
    print("   ✅ live_trader")
except Exception as e:
    print(f"   ❌ live_trader: {e}")
    print()
    print("   ERROR DETALLADO:")
    traceback.print_exc()
    print()
    print("   Este es probablemente el problema.")
    print("   live_trader está fallando al importar.")

print()

# Test 3: Intentar crear el bot
print("3. Probando crear instancia del bot...")
try:
    from discord_bot import TradingBot
    print("   ✅ discord_bot importado")
    
    # Intentar crear instancia
    bot = TradingBot()
    print("   ✅ Instancia de TradingBot creada")
    
    # Verificar comandos registrados
    commands_list = [cmd.name for cmd in bot.commands]
    print(f"   ✅ Comandos registrados: {', '.join(commands_list)}")
    
    if 'start' in commands_list:
        print("   ✅ Comando 'start' está registrado")
    else:
        print("   ❌ Comando 'start' NO está registrado")
    
except Exception as e:
    print(f"   ❌ Error creando bot: {e}")
    print()
    print("   ERROR DETALLADO:")
    traceback.print_exc()

print()
print("="*70)
print("✅ DIAGNÓSTICO COMPLETO")
print("="*70)