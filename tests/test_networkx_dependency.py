"""Tests for explicit NetworkX dependency and NetworkX >= 2.0 compatibility."""

# This file is part of pycopancore.
#
# Copyright (C) 2016-2026 by COPAN team at Potsdam Institute for Climate
# Impact Research
#
# URL: <http://www.pik-potsdam.de/copan/software>
# Contact: core@pik-potsdam.de
# License: BSD 2-clause license

from importlib import metadata
import re

import networkx as nx

from pycopancore.model_components import base
from pycopancore.models import base_only as M
from pycopancore.runners.runner import Runner


class _World(base.World):
    pass


class _SocialSystem(base.SocialSystem):
    pass


class _Cell(base.Cell):
    pass


class _Individual(base.Individual):
    pass


class _Group(base.Group):
    pass


class _Culture(base.Culture):
    pass


class _Metabolism(base.Metabolism):
    pass


class _Environment(base.Environment):
    pass


class _BaseGraphModel(base.Model):
    name = "NetworkX compatibility test model"
    description = "Minimal base model exercising NetworkX graphs"
    entity_types = [_World, _SocialSystem, _Cell, _Individual, _Group]
    process_taxa = [_Environment, _Metabolism, _Culture]


def _requirement_name(req_str):
    """Extract normalized distribution name from a PEP 508 requirement string."""
    match = re.match(r"^\s*([A-Za-z0-9._-]+)", req_str)
    assert match is not None, f"Could not parse requirement: {req_str!r}"
    return match.group(1).lower().replace("_", "-")


def test_package_metadata_declares_networkx_explicitly():
    """pycopancore should depend on networkx directly, not via python-louvain."""
    reqs = metadata.requires("pycopancore") or []
    core_reqs = [r for r in reqs if "; extra ==" not in r]
    core_names = {_requirement_name(r) for r in core_reqs}

    assert "networkx" in core_names
    assert "python-louvain" not in core_names


def test_base_component_networks_with_networkx():
    """Base taxa and entities manage NetworkX Graph/DiGraph instances cleanly."""
    model = _BaseGraphModel()
    assert isinstance(model.explicit_digraph, nx.DiGraph)
    assert isinstance(model.ODE_digraph, nx.DiGraph)
    assert len(list(model.explicit_digraph.nodes())) > 0

    env = _Environment()
    met = _Metabolism()
    cul = _Culture()
    world = _World(environment=env, metabolism=met)
    world.culture = cul

    soc = _SocialSystem(world=world)
    cell = _Cell(social_system=soc, terrestrial_carbon=2.0, fossil_carbon=3.0)
    ind1 = _Individual(cell=cell)
    ind2 = _Individual(cell=cell)

    assert isinstance(env.geographic_network, nx.Graph)
    assert isinstance(cul.acquaintance_network, nx.Graph)
    assert isinstance(cul.group_membership_network, nx.DiGraph)
    assert isinstance(world.acquaintance_network, nx.Graph)
    assert isinstance(world.group_membership_network, nx.DiGraph)
    assert ind1 in cul.acquaintance_network
    assert ind2 in cul.acquaintance_network

    cul.acquaintance_network.add_edge(ind1, ind2)
    assert list(ind1.acquaintances) == [ind2]
    assert list(ind2.acquaintances) == [ind1]

    ind2.deactivate()
    assert ind2 not in cul.acquaintance_network
    assert list(ind1.acquaintances) == []

    ind2.reactivate()
    assert ind2 in cul.acquaintance_network
    cul.acquaintance_network.add_edge(ind1, ind2)

    # World-level fallback when no Culture taxon is attached to the World
    world_no_cul = _World(environment=env, metabolism=met, culture=None)
    soc_no_cul = _SocialSystem(world=world_no_cul)
    cell_no_cul = _Cell(social_system=soc_no_cul)
    ind3 = _Individual(cell=cell_no_cul)
    ind4 = _Individual(cell=cell_no_cul)
    assert ind3 in world_no_cul.acquaintance_network
    world_no_cul.acquaintance_network.add_edge(ind3, ind4)
    assert list(ind3.acquaintances) == [ind4]

    runner = Runner(model=model)
    traj = runner.run(
        t_0=0,
        t_1=1,
        dt=1,
        add_to_output=[_Culture.acquaintance_network],
    )
    assert cul in traj[_Culture.acquaintance_network]
    recorded_graph = traj[_Culture.acquaintance_network][cul][-1]
    assert isinstance(recorded_graph, nx.Graph)
    assert recorded_graph.number_of_edges() == 1
    assert set(recorded_graph.nodes()) == {ind1, ind2}


def test_individual_network_properties_without_culture_or_world():
    """Fallback network getters return empty Graphs without raising NameError."""

    class _DetachedCell:
        world = None
        culture = None
        social_system = None
        _individuals = set()

    ind = object.__new__(M.Individual)
    ind._cell = _DetachedCell()

    acq = ind.acquaintances
    groups = ind.group_memberships
    assert isinstance(acq, nx.Graph)
    assert isinstance(groups, nx.Graph)
    assert len(acq) == 0
    assert len(groups) == 0
