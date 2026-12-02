from fastapi.testclient import TestClient
from tests.conftest import login_as


def test_saved_plot_projects_missing_file_resilience_and_presets(app_client: TestClient):
    me = login_as(app_client, "admin", "admin123").json()
    home = me["home_workspace_id"]

    # Create a second user and shared workspace
    bob = app_client.post(
        "/api/users",
        json={"username": "bob", "display_name": "Bob", "password": "pw1234", "role": "user"},
    ).json()
    shared_ws = app_client.post(
        "/api/workspaces",
        json={"name": "Shared MD", "members": [{"user_id": bob["id"], "role": "viewer"}]},
    ).json()

    f1 = app_client.post(
        f"/api/workspaces/{shared_ws['id']}/upload",
        files=[("files", ("rmsd_300k.dat", b"#Frame RMSD\n1 0.5\n2 1.0\n", "text/plain"))],
    ).json()[0]

    # Save full plot project in shared workspace
    proj_res = app_client.post(
        "/api/plots/projects",
        json={
            "workspace_id": shared_ws["id"],
            "name": "Figura 1 - RMSD",
            "description": "Comparacao 300K",
            "config": {
                "layoutMode": "overlay",
                "series": [{"id": "s1", "nodeId": f1["id"], "name": "300K Rep 1", "xCol": "Frame", "yCol": "RMSD"}],
            },
        },
    )
    assert proj_res.status_code == 201
    proj = proj_res.json()

    # Bob (viewer) can list & open the saved project, but cannot overwrite or delete it
    app_client.post("/api/auth/logout")
    assert login_as(app_client, "bob", "pw1234").status_code == 200
    list_res = app_client.get("/api/plots/projects")
    assert any(p["id"] == proj["id"] for p in list_res.json())
    get_res = app_client.get(f"/api/plots/projects/{proj['id']}")
    assert get_res.status_code == 200
    assert get_res.json()["missing_node_ids"] == []
    assert app_client.put(
        f"/api/plots/projects/{proj['id']}",
        json={"name": "Hack", "config": {}},
    ).status_code == 403
    assert app_client.delete(f"/api/plots/projects/{proj['id']}").status_code == 403

    # Admin deletes source file -> reopening project still succeeds and flags missing_node_ids!
    app_client.post("/api/auth/logout")
    assert login_as(app_client, "admin", "admin123").status_code == 200
    assert app_client.delete(f"/api/nodes/{f1['id']}").status_code == 200
    reopen = app_client.get(f"/api/plots/projects/{proj['id']}")
    assert reopen.status_code == 200
    assert f1["id"] in reopen.json()["missing_node_ids"]

    # Presets: private vs shared
    p_priv = app_client.post(
        "/api/plots/presets",
        json={"name": "Meu Estilo", "is_shared": False, "config": {"theme": "publication"}},
    )
    p_shared = app_client.post(
        "/api/plots/presets",
        json={"name": "Padrao Lab Nature", "is_shared": True, "config": {"theme": "publication", "palette": "nature"}},
    )
    assert p_priv.status_code == 201
    assert p_shared.status_code == 201

    app_client.post("/api/auth/logout")
    assert login_as(app_client, "bob", "pw1234").status_code == 200
    bob_presets = app_client.get("/api/plots/presets").json()
    preset_names = {p["name"] for p in bob_presets}
    assert "Padrao Lab Nature" in preset_names
    assert "Meu Estilo" not in preset_names
