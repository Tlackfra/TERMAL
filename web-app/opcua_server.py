import asyncio
from asyncua import Server, ua
import datetime

async def main():
    server = Server()
    await server.init()
    server.set_endpoint("opc.tcp://0.0.0.0:4840")
    
    # Регистрируем namespace
    idx = await server.register_namespace("ThermalMonitoring")
    
    # Получаем узлы
    root = server.nodes.root
    objects = server.nodes.objects
    
    # Создаем объект с явным NodeId
    thermal_id = ua.NodeId("ThermalMonitoring", idx)
    thermal_node = await objects.add_object(thermal_id, "ThermalMonitoring", ua.ObjectIds.FolderType)
    
    # Создаем переменные
    temp_id = ua.NodeId("SystemTemperature", idx)
    temp_node = await thermal_node.add_variable(temp_id, "SystemTemperature", 25.0, ua.VariantType.Double)
    
    status_id = ua.NodeId("SystemStatus", idx)
    status_node = await thermal_node.add_variable(status_id, "SystemStatus", "NORMAL", ua.VariantType.String)
    
    await temp_node.set_writable(True)
    await status_node.set_writable(True)
    
    print(f"Сервер запущен: opc.tcp://0.0.0.0:4840")
    print(f"Узлы: ThermalMonitoring.SystemTemperature, ThermalMonitoring.SystemStatus")
    
    async with server:
        count = 0
        while True:
            await asyncio.sleep(1)
            count += 1
            
            temp = 25.0 + (count % 60) * 0.5
            await temp_node.write_value(temp)
            
            if temp > 70:
                await status_node.write_value("ALARM")
            elif temp > 50:
                await status_node.write_value("WARNING")
            else:
                await status_node.write_value("NORMAL")

if __name__ == "__main__":
    asyncio.run(main())