#!/usr/bin/env python3
# test_bot.py - Bot mínimo para probar comandos

import discord
from discord.ext import commands
from dotenv import load_dotenv
import os

load_dotenv()

# Configurar intents
intents = discord.Intents.default()
intents.message_content = True  # CRÍTICO

# Crear bot
bot = commands.Bot(command_prefix='!', intents=intents)

@bot.event
async def on_ready():
    print(f'✅ Bot conectado como {bot.user}')
    print(f'📝 Prefix: !')
    print(f'🔑 Message Content Intent: {intents.message_content}')
    print()
    print('Prueba estos comandos:')
    print('  !ping')
    print('  !test')
    print('  !start')

@bot.event
async def on_message(message):
    # No responder a sí mismo
    if message.author == bot.user:
        return
    
    # Debug: mostrar todos los mensajes recibidos
    print(f'📨 Mensaje recibido: "{message.content}" de {message.author}')
    
    # Procesar comandos
    await bot.process_commands(message)

@bot.command(name='ping')
async def ping(ctx):
    """Comando de prueba simple"""
    await ctx.send('🏓 Pong!')
    print(f'✅ Comando ping ejecutado')

@bot.command(name='test')
async def test(ctx):
    """Comando de prueba"""
    await ctx.send('✅ El bot está funcionando correctamente!')
    print(f'✅ Comando test ejecutado')

@bot.command(name='start')
async def start(ctx):
    """Comando start de prueba"""
    await ctx.send('🚀 Comando START funciona!')
    print(f'✅ Comando start ejecutado')

@bot.command(name='ayura')
async def help_command(ctx):
    """Muestra ayuda"""
    msg = """
**Comandos de Prueba:**
`!ping` - Responde con Pong
`!test` - Verifica que el bot funciona
`!start` - Prueba el comando start
`!help` - Muestra este mensaje
    """
    await ctx.send(msg)

# Ejecutar bot
token = os.getenv('DISCORD_TOKEN')

if not token:
    print('❌ Error: DISCORD_TOKEN no encontrado en .env')
    exit(1)

print('🤖 Iniciando bot de prueba...')
print('='*50)

try:
    bot.run(token)
except discord.LoginFailure:
    print('❌ Error: Token inválido')
except Exception as e:
    print(f'❌ Error: {e}')


