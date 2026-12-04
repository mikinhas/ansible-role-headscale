"""Testinfra tests for ansible-role-headscale."""

import pytest


# Directories

def test_data_dir_exists(host):
    """Verify that the data directory exists."""
    d = host.file("/opt/headscale")
    assert d.exists
    assert d.is_directory
    assert d.user == "root"
    assert d.group == "root"
    assert d.mode == 0o700


def test_data_subdir_exists(host):
    """Verify that the data subdirectory exists."""
    d = host.file("/opt/headscale/data")
    assert d.exists
    assert d.is_directory


def test_config_dir_exists(host):
    """Verify that the config directory exists."""
    d = host.file("/opt/headscale/config")
    assert d.exists
    assert d.is_directory
    assert d.user == "root"
    assert d.group == "root"
    assert d.mode == 0o700


# Configuration

def test_config_file_exists(host):
    """Verify that the headscale config file exists."""
    f = host.file("/opt/headscale/config/config.yaml")
    assert f.exists
    assert f.is_file
    assert f.user == "root"
    assert f.group == "root"
    assert f.mode == 0o600


def test_config_contains_server_url(host):
    """Verify that the config contains the correct server URL."""
    f = host.file("/opt/headscale/config/config.yaml")
    assert 'server_url: "https://headscale.test.local"' in f.content_string


def test_config_contains_listen_addr(host):
    """Verify that the config contains the listen address."""
    f = host.file("/opt/headscale/config/config.yaml")
    assert 'listen_addr: "0.0.0.0:8080"' in f.content_string


def test_config_contains_database(host):
    """Verify that the config contains database settings."""
    f = host.file("/opt/headscale/config/config.yaml")
    content = f.content_string
    assert "type: sqlite" in content
    assert "path: \"/var/lib/headscale/db.sqlite\"" in content


def test_config_contains_dns(host):
    """Verify that the config contains DNS settings."""
    f = host.file("/opt/headscale/config/config.yaml")
    content = f.content_string
    assert "magic_dns: true" in content
    assert 'base_domain: "tailnet.internal"' in content


# Docker container

def test_headscale_container_is_running(host):
    """Verify that the headscale container is running."""
    result = host.run("docker ps --filter name=headscale --format '{{.Status}}'")
    assert result.rc == 0
    assert "Up" in result.stdout


def test_headscale_container_image(host):
    """Verify that the container uses the correct image."""
    result = host.run("sudo docker inspect headscale --format '{{.Config.Image}}'")
    assert result.rc == 0
    assert "headscale/headscale" in result.stdout


def test_headscale_container_volumes(host):
    """Verify that the container has correct volume mounts."""
    result = host.run("sudo docker inspect headscale --format '{{.Mounts}}'")
    assert result.rc == 0
    assert "/opt/headscale/config" in result.stdout
    assert "/opt/headscale/data" in result.stdout


def test_headscale_container_network(host):
    """Verify that the container is attached to the default bridge network."""
    result = host.run(
        "sudo docker inspect headscale --format '{{json .NetworkSettings.Networks}}'"
    )
    assert result.rc == 0
    assert '"bridge"' in result.stdout


# Users

@pytest.mark.parametrize("user", ["alice", "bob"])
def test_headscale_user_exists(host, user):
    """Verify that headscale users are created."""
    result = host.run("sudo docker exec headscale headscale users list")
    assert result.rc == 0
    assert user in result.stdout


@pytest.mark.parametrize("user", ["alice", "bob"])
def test_headscale_preauthkey_exists(host, user):
    """Verify that preauthkeys are generated for users."""
    result = host.run(
        f"sudo docker exec headscale headscale preauthkeys list -o json"
    )
    assert result.rc == 0
    assert user in result.stdout


def test_unmanaged_user_is_deleted(host):
    """Verify that a user missing from headscale_users is destroyed.

    The user is created by the side effect playbook, which then applies the
    role again.
    """
    result = host.run("sudo docker exec headscale headscale users list -o json")
    assert result.rc == 0
    assert "alice" in result.stdout
    assert "carol" not in result.stdout


def test_unmanaged_user_preauthkey_file_is_removed(host):
    """Verify that the preauthkey file of a destroyed user is removed."""
    assert not host.file("/opt/headscale/preauthkeys/carol.key").exists


# Preauthkeys

def test_preauthkeys_dir_exists(host):
    """Verify that the preauthkeys directory exists."""
    d = host.file("/opt/headscale/preauthkeys")
    assert d.exists
    assert d.is_directory
    assert d.user == "root"
    assert d.mode == 0o700


@pytest.mark.parametrize("user", ["alice", "bob"])
def test_preauthkey_file_exists(host, user):
    """Verify that a preauthkey file is created for each user."""
    f = host.file(f"/opt/headscale/preauthkeys/{user}.key")
    assert f.exists
    assert f.is_file
    assert f.user == "root"
    assert f.mode == 0o600
    assert f.content_string.startswith("hskey-auth-")


def test_preauthkey_is_regenerated_on_demand(host):
    """Verify that headscale_preauthkeys_regenerate creates a new key.

    The side effect playbook keeps a copy of the first keys, then applies the
    role again asking for a new key for alice only.
    """
    before = host.file("/root/alice.key.before").content_string
    after = host.file("/opt/headscale/preauthkeys/alice.key").content_string
    assert after.startswith("hskey-auth-")
    assert after != before


def test_preauthkey_is_kept_by_default(host):
    """Verify that a key is left alone when its file already exists."""
    before = host.file("/root/bob.key.before").content_string
    after = host.file("/opt/headscale/preauthkeys/bob.key").content_string
    assert after == before
