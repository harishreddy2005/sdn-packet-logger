# SDN Packet Logger — Mininet + Ryu (OpenFlow 1.3)

> **Course:** Computer Networks — UE24CS252B  
> **Project:** SDN Mininet-based Simulation (Orange Problem)  
> **Controller:** Ryu | **Protocol:** OpenFlow 1.3 | **Emulator:** Mininet

---

## Problem Statement

In traditional networks, switches make forwarding decisions independently using MAC address tables — the control plane is distributed and embedded in each device. This makes traffic monitoring, policy enforcement, and dynamic control difficult.

This project implements an **SDN (Software Defined Networking)** solution where:
- The **control plane is centralized** in a Ryu controller
- The **data plane** (OVS switch) only forwards packets as instructed
- Every packet is **intercepted, logged, and analyzed** by the controller before forwarding
- **Explicit OpenFlow flow rules** (match → action) ar
e installed dynamically

---

## Topology

```
    h1 (10.0.0.1)
      \
       s1 (OVS Switch, OpenFlow 1.3) ——— Ryu Controller (127.0.0.1:6653)
      / \
    h2   h3
(10.0.0.2) (10.0.0.3)
```

| Component | Details |
|---|---|
| Hosts | 3 (h1, h2, h3) |
| Switch | 1 OVS switch (s1) |
| Controller | Ryu, remote @ 127.0.0.1:6653 |
| Protocol | OpenFlow 1.3 |

**Design Justification:**
- Single switch keeps focus on **controller logic**, not topology complexity
- 3 hosts generate 6 bidirectional flows — enough to demonstrate logging meaningfully
- OpenFlow 1.3 provides better match-action support than older versions
- OVS (Open vSwitch) is industry-standard and fully OpenFlow-compatible

---

## Controller Logic

`controller.py` implements a **Learning Switch + Packet Logger**:

1. **Table-miss rule** — On switch connect, installs a catch-all rule (priority=0) that sends every unmatched packet to the controller
2. **packet_in handler** — For every arriving packet:
   - Logs timestamp, switch ID, port, source MAC → destination MAC
   - Learns the MAC-to-port mapping
   - If destination is known: installs a **flow rule** (priority=1, idle_timeout=10s) and forwards
   - If destination is unknown: **floods** out all ports
3. **Flow rule format:**
   ```
   match:  in_port, eth_src, eth_dst
   action: output(port)
   priority: 1, idle_timeout: 10s, hard_timeout: 30s
   ```

---

## Setup & Execution

### Prerequisites
- Ubuntu 20.04 / 22.04 VM
- Mininet installed
- Ryu installed in a virtual environment

### Step 1 — Install dependencies
```bash
sudo apt update
sudo apt install mininet -y
pip install ryu
```

### Step 2 — Activate virtual environment (if using one)
```bash
source sdn-env/bin/activate
```

### Step 3 — Start Ryu Controller (Terminal 1)
```bash
ryu-manager controller.py
```
You should see:
```
PacketLogger Controller Started
Protocol : OpenFlow 1.3
[+] Switch connected: DPID=1
[+] Table-miss flow installed on switch 1
```

### Step 4 — Clean up old Mininet state (Terminal 2)
```bash
sudo mn -c
```

### Step 5 — Launch Mininet Topology (Terminal 2)
```bash
sudo mn --topo single,3 --controller=remote,ip=127.0.0.1,port=6653 --switch ovsk,protocols=OpenFlow13
```

**OR using topology.py (runs all tests automatically):**
```bash
sudo python3 topology.py
```

### Step 6 — Run tests inside Mininet CLI
```bash
mininet> pingall
mininet> h1 ping -c 4 h2
mininet> iperf h1 h2
```

### Step 7 — View flow table
```bash
sudo ovs-ofctl -O OpenFlow13 dump-flows s1
```

### Step 8 — Cleanup
```bash
sudo mn -c
```

---

## Expected Output

### Controller Terminal (Ryu)
```
[01:40:12.345] Packet #0001 | Switch=1 | Port=1 | 0a:de:53:c2:5c:3f -> 33:33:00:00:00:16
[01:40:12.346] Packet #0002 | Switch=1 | Port=2 | de:5f:ae:24:4e:8b -> 33:33:ff:2c:5c:3f
  [KNOWN] de:5f:ae:24:4e:8b is on port 2 -> Installing flow rule
  [FLOOD] ff:ff:ff:ff:ff:ff unknown -> Flooding out all ports
```

### Mininet Terminal (pingall)
```
*** Ping: testing ping reachability
h1 -> h2 h3
h2 -> h1 h3
h3 -> h1 h2
*** Results: 0% dropped (6/6 received)
```

### Flow Table (after pingall)
```
cookie=0x0, duration=2s, table=0, n_packets=6, priority=1,
  in_port=1,dl_src=0a:de:53:c2:5c:3f,dl_dst=de:5f:ae:24:4e:8b
  actions=output:2
```

---

## Test Scenarios

### Scenario 1 — Connectivity Test (Forwarding)
```bash
mininet> pingall
```
**Expected:** `0% dropped (6/6 received)`  
**Proves:** Controller correctly handles packet_in and installs forwarding rules

### Scenario 2 — Packet Monitoring (Logging)
Watch the Ryu controller terminal while running pingall.  
**Expected:** Every packet is logged with timestamp, MAC src → dst  
**Proves:** Controller intercepts and monitors all traffic

### Scenario 3 — Throughput (iperf)
```bash
mininet> iperf h1 h2
```
**Expected:** ~900+ Mbps (virtual loopback)  
**Proves:** Flow rules installed correctly, traffic flows without bottleneck

---

## Performance Analysis

| Metric | Result |
|---|---|
| Packet Loss | 0% (6/6 pingall) |
| First-ping latency | Slightly higher (controller involvement) |
| Subsequent latency | Low (flow rule installed, no controller) |
| Throughput (iperf) | ~900+ Mbps on loopback |
| Flow rules installed | Visible via `ovs-ofctl dump-flows s1` |

---

## Proof of Execution

Screenshots and logs are included in the `/screenshots` folder:
- `pingall_output.png` — 0% packet loss result
- `controller_logs.png` — Ryu packet logging output
- `flow_table.png` — OVS flow table after pingall

---

## References

1. Mininet Overview — https://mininet.org/overview/
2. Mininet Walkthrough — https://mininet.org/walkthrough/
3. Ryu SDN Framework — https://ryu.readthedocs.io/
4. OpenFlow 1.3 Specification — https://opennetworking.org/wp-content/uploads/2014/10/openflow-spec-v1.3.0.pdf
5. Open vSwitch — https://www.openvswitch.org/
6. Mininet GitHub — https://github.com/mininet/mininet
