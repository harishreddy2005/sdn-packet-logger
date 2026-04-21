"""
SDN Packet Logger Controller
============================
Ryu-based OpenFlow 1.3 controller that:
- Handles packet_in events from the switch
- Logs source -> destination MAC for every packet
- Implements a basic learning switch with flow rule installation
- Demonstrates match-action logic using OpenFlow

Author: SDN Mininet Project
Controller: Ryu
Protocol: OpenFlow 1.3
"""

from ryu.base import app_manager
from ryu.controller import ofp_event
from ryu.controller.handler import CONFIG_DISPATCHER, MAIN_DISPATCHER
from ryu.controller.handler import set_ev_cls
from ryu.ofproto import ofproto_v1_3
from ryu.lib.packet import packet, ethernet, ether_types
import logging
import datetime


class PacketLogger(app_manager.RyuApp):
    """
    PacketLogger: A Ryu controller application that logs all packets
    and implements a learning switch with explicit flow rule installation.
    """

    OFP_VERSIONS = [ofproto_v1_3.OFP_VERSION]

    def __init__(self, *args, **kwargs):
        super(PacketLogger, self).__init__(*args, **kwargs)
        # MAC learning table: {dpid: {mac: port}}
        self.mac_to_port = {}
        self.packet_count = 0
        logging.basicConfig(level=logging.INFO)
        self.logger.info("=" * 60)
        self.logger.info("  PacketLogger Controller Started")
        self.logger.info("  Protocol : OpenFlow 1.3")
        self.logger.info("=" * 60)

    @set_ev_cls(ofp_event.EventOFPSwitchFeatures, CONFIG_DISPATCHER)
    def switch_features_handler(self, ev):
        """
        Called when a switch connects to the controller.
        Installs a table-miss flow entry so all unmatched packets
        are sent to the controller (packet_in).
        """
        datapath = ev.msg.datapath
        ofproto = datapath.ofproto
        parser = datapath.ofproto_parser

        self.logger.info(f"[+] Switch connected: DPID={datapath.id}")

        # Table-miss flow entry: match everything, send to controller
        match = parser.OFPMatch()
        actions = [parser.OFPActionOutput(ofproto.OFPP_CONTROLLER,
                                          ofproto.OFPCML_NO_BUFFER)]
        self._add_flow(datapath, priority=0, match=match, actions=actions)
        self.logger.info(f"[+] Table-miss flow installed on switch {datapath.id}")

    def _add_flow(self, datapath, priority, match, actions, idle_timeout=0, hard_timeout=0):
        """
        Helper: Install a flow rule on the switch.

        Args:
            datapath    : Switch reference
            priority    : Flow rule priority (higher = matched first)
            match       : OFPMatch object (what to match)
            actions     : List of actions (what to do)
            idle_timeout: Remove rule after N seconds of inactivity (0 = never)
            hard_timeout: Remove rule after N seconds regardless (0 = never)
        """
        ofproto = datapath.ofproto
        parser = datapath.ofproto_parser

        inst = [parser.OFPInstructionActions(ofproto.OFPIT_APPLY_ACTIONS, actions)]
        mod = parser.OFPFlowMod(
            datapath=datapath,
            priority=priority,
            match=match,
            instructions=inst,
            idle_timeout=idle_timeout,
            hard_timeout=hard_timeout
        )
        datapath.send_msg(mod)

    @set_ev_cls(ofp_event.EventOFPPacketIn, MAIN_DISPATCHER)
    def packet_in_handler(self, ev):
        """
        Core handler: Called for every packet the switch sends to controller.
        - Logs source -> destination MAC
        - Learns MAC-to-port mapping
        - Installs flow rules for known destinations
        - Floods for unknown destinations
        """
        msg = ev.msg
        datapath = msg.datapath
        ofproto = datapath.ofproto
        parser = datapath.ofproto_parser
        in_port = msg.match['in_port']

        # Parse the incoming packet
        pkt = packet.Packet(msg.data)
        eth = pkt.get_protocols(ethernet.ethernet)[0]

        # Ignore LLDP packets
        if eth.ethertype == ether_types.ETH_TYPE_LLDP:
            return

        src_mac = eth.src
        dst_mac = eth.dst
        dpid = datapath.id
        self.packet_count += 1

        # === LOGGING: Print packet info ===
        timestamp = datetime.datetime.now().strftime("%H:%M:%S.%f")[:-3]
        self.logger.info(
            f"[{timestamp}] Packet #{self.packet_count:04d} | "
            f"Switch={dpid} | Port={in_port} | "
            f"{src_mac} -> {dst_mac}"
        )

        # === LEARNING: Record which port this MAC came from ===
        self.mac_to_port.setdefault(dpid, {})
        self.mac_to_port[dpid][src_mac] = in_port

        # === FORWARDING: Lookup destination port ===
        if dst_mac in self.mac_to_port[dpid]:
            out_port = self.mac_to_port[dpid][dst_mac]
            self.logger.info(
                f"  [KNOWN] {dst_mac} is on port {out_port} -> Installing flow rule"
            )
            # Install a flow rule so future packets don't come to controller
            match = parser.OFPMatch(in_port=in_port, eth_dst=dst_mac, eth_src=src_mac)
            actions = [parser.OFPActionOutput(out_port)]
            # Flow rule with idle timeout of 10s for demonstration
            self._add_flow(datapath, priority=1, match=match,
                           actions=actions, idle_timeout=10, hard_timeout=30)
        else:
            # Destination unknown -> flood
            out_port = ofproto.OFPP_FLOOD
            self.logger.info(
                f"  [FLOOD] {dst_mac} unknown -> Flooding out all ports"
            )

        # Send the current packet out
        actions = [parser.OFPActionOutput(out_port)]
        out = parser.OFPPacketOut(
            datapath=datapath,
            buffer_id=msg.buffer_id,
            in_port=in_port,
            actions=actions,
            data=msg.data if msg.buffer_id == ofproto.OFP_NO_BUFFER else None
        )
        datapath.send_msg(out)
