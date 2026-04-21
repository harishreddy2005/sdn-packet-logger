"""
SDN Mininet Topology
====================
Creates a single-switch, 3-host topology and connects
it to a remote Ryu controller running on localhost:6653.

Usage:
    sudo python3 topology.py

Requirements:
    - Mininet installed
    - Ryu controller running: ryu-manager controller.py
"""

from mininet.net import Mininet
from mininet.node import RemoteController, OVSSwitch
from mininet.topo import SingleSwitchTopo
from mininet.log import setLogLevel, info
from mininet.cli import CLI
import subprocess
import time


def create_network():
    """
    Build and run the SDN topology:
    - 1 OVS switch (OpenFlow 1.3)
    - 3 hosts (h1, h2, h3)
    - Remote Ryu controller at 127.0.0.1:6653
    """

    setLogLevel('info')

    info("=" * 55 + "\n")
    info("  SDN Packet Logger - Mininet Topology\n")
    info("  Topology : Single switch, 3 hosts\n")
    info("  Protocol : OpenFlow 1.3\n")
    info("  Controller: Ryu @ 127.0.0.1:6653\n")
    info("=" * 55 + "\n")

    # Define topology: 1 switch, 3 hosts
    topo = SingleSwitchTopo(k=3)

    # Create Mininet network with remote Ryu controller
    net = Mininet(
        topo=topo,
        controller=lambda name: RemoteController(
            name,
            ip='127.0.0.1',
            port=6653
        ),
        switch=OVSSwitch,
        autoSetMacs=True
    )

    # Force OpenFlow 1.3 on the switch
    for switch in net.switches:
        switch.cmd('ovs-vsctl set bridge', switch.name,
                   'protocols=OpenFlow13')

    info("\n[+] Starting network...\n")
    net.start()

    # Give controller time to connect
    time.sleep(2)

    # -------------------------------------------------------
    # TEST SCENARIO 1: Basic Connectivity (pingall)
    # -------------------------------------------------------
    info("\n" + "=" * 55 + "\n")
    info("  TEST SCENARIO 1: Connectivity Test (pingall)\n")
    info("=" * 55 + "\n")
    result = net.pingAll()

    # -------------------------------------------------------
    # TEST SCENARIO 2: Individual ping h1 -> h2
    # -------------------------------------------------------
    info("\n" + "=" * 55 + "\n")
    info("  TEST SCENARIO 2: Individual Ping h1 -> h2\n")
    info("=" * 55 + "\n")
    h1, h2 = net.get('h1', 'h2')
    ping_result = h1.cmd('ping -c 4 ' + h2.IP())
    info(ping_result)

    # -------------------------------------------------------
    # TEST SCENARIO 3: Throughput test with iperf
    # -------------------------------------------------------
    info("\n" + "=" * 55 + "\n")
    info("  TEST SCENARIO 3: Throughput Test (iperf h1 -> h2)\n")
    info("=" * 55 + "\n")
    info("[*] Starting iperf server on h2...\n")
    h2.cmd('iperf -s &')
    time.sleep(1)
    info("[*] Running iperf client on h1 -> h2 for 5 seconds...\n")
    iperf_result = h1.cmd('iperf -c ' + h2.IP() + ' -t 5')
    info(iperf_result)

    # -------------------------------------------------------
    # Show flow table after tests
    # -------------------------------------------------------
    info("\n" + "=" * 55 + "\n")
    info("  FLOW TABLE on Switch s1:\n")
    info("=" * 55 + "\n")
    flow_table = net.switches[0].cmd('ovs-ofctl -O OpenFlow13 dump-flows s1')
    info(flow_table + "\n")

    # Drop into interactive CLI for live demo
    info("\n[+] Entering Mininet CLI for live demo...\n")
    info("[*] Try: pingall, h1 ping h2, iperf, nodes, net, dump\n")
    CLI(net)

    # Cleanup
    info("\n[+] Stopping network...\n")
    net.stop()


if __name__ == '__main__':
    create_network()
