import io
import json
import zipfile
from fastapi.testclient import TestClient
from tests.conftest import login_as


def _create_user(client: TestClient, username: str, display_name: str, password: str = "pass1234"):
    res = client.post(
        "/api/users",
        json={"username": username, "display_name": display_name, "password": password, "role": "user"},
    )
    assert res.status_code == 201
    return res.json()


def test_private_home_isolation_and_shared_workspace_roles(app_client: TestClient):
    assert login_as(app_client, "admin", "admin123").status_code == 200
    alice = _create_user(app_client, "alice", "Alice")
    bob = _create_user(app_client, "bob", "Bob")
    carol = _create_user(app_client, "carol", "Carol")

    # Login as Alice and upload a private file
    app_client.post("/api/auth/logout")
    alice_me = login_as(app_client, "alice", "pass1234").json()
    alice_home = alice_me["home_workspace_id"]

    up = app_client.post(
        f"/api/workspaces/{alice_home}/upload",
        files=[("files", ("secret.dat", b"1 0.5\n2 0.7\n", "text/plain"))],
    )
    assert up.status_code == 201
    secret_node = up.json()[0]

    # Alice creates a shared workspace with Bob (viewer) and Carol (editor)
    ws_res = app_client.post(
        "/api/workspaces",
        json={
            "name": "Projeto Proteina X",
            "members": [
                {"user_id": bob["id"], "role": "viewer"},
                {"user_id": carol["id"], "role": "editor"},
            ],
        },
    )
    assert ws_res.status_code == 201
    shared_ws = ws_res.json()
    assert shared_ws["kind"] == "shared"
    assert shared_ws["my_role"] == "owner"

    # Copy secret.dat from Alice's home to shared workspace
    cp = app_client.post(
        f"/api/nodes/{secret_node['id']}/copy",
        json={"target_workspace_id": shared_ws["id"], "target_parent_id": None},
    )
    assert cp.status_code == 201
    shared_node = cp.json()

    # Login as Admin -> still CANNOT access Alice's private home!
    app_client.post("/api/auth/logout")
    assert login_as(app_client, "admin", "admin123").status_code == 200
    assert app_client.get(f"/api/workspaces/{alice_home}/nodes").status_code == 403
    assert app_client.get(f"/api/nodes/{secret_node['id']}/download").status_code == 403

    # Login as Bob (viewer)
    app_client.post("/api/auth/logout")
    assert login_as(app_client, "bob", "pass1234").status_code == 200
    # Bob cannot access Alice's private home
    assert app_client.get(f"/api/workspaces/{alice_home}/nodes").status_code == 403
    # Bob CAN list and download from shared workspace
    assert app_client.get(f"/api/workspaces/{shared_ws['id']}/nodes").status_code == 200
    dl = app_client.get(f"/api/nodes/{shared_node['id']}/download")
    assert dl.status_code == 200
    assert b"1 0.5" in dl.content
    # Bob CANNOT upload, rename, or delete in shared workspace
    assert app_client.post(
        f"/api/workspaces/{shared_ws['id']}/upload",
        files=[("files", ("b.dat", b"1 1\n", "text/plain"))],
    ).status_code == 403
    assert app_client.patch(
        f"/api/nodes/{shared_node['id']}", json={"name": "hacked.dat"}
    ).status_code == 403
    assert app_client.delete(f"/api/nodes/{shared_node['id']}").status_code == 403
    # Bob CANNOT smuggle Alice's private node in a zip download
    zip_attack = app_client.post(
        "/api/nodes/download-zip",
        json={"node_ids": [shared_node["id"], secret_node["id"]]},
    )
    assert zip_attack.status_code == 403

    # Login as Carol (editor)
    app_client.post("/api/auth/logout")
    assert login_as(app_client, "carol", "pass1234").status_code == 200
    up_c = app_client.post(
        f"/api/workspaces/{shared_ws['id']}/upload",
        files=[("files", ("rmsf.dat", b"1 1.2\n2 1.4\n", "text/plain"))],
    )
    assert up_c.status_code == 201
    # Editor CANNOT modify workspace members or delete workspace
    assert app_client.put(
        f"/api/workspaces/{shared_ws['id']}/members",
        json={"members": []},
    ).status_code == 403
    assert app_client.delete(f"/api/workspaces/{shared_ws['id']}").status_code == 403


def test_folder_upload_path_traversal_duplicates_search_and_zip(app_client: TestClient):
    me = login_as(app_client, "admin", "admin123").json()
    home = me["home_workspace_id"]

    # Create folder and reject duplicate at root (parent_id IS NULL)
    f1 = app_client.post(f"/api/workspaces/{home}/folders", json={"name": "MD_Runs"})
    assert f1.status_code == 201
    f_dup = app_client.post(f"/api/workspaces/{home}/folders", json={"name": "MD_Runs"})
    assert f_dup.status_code == 409

    # Upload nested folder hierarchy with Windows backslashes
    rel_paths = json.dumps([
        "300K\\rep1\\rmsd.dat",
        "300K/rep2/rmsd.dat",
        "350K/rep1/rmsf.dat",
    ])
    up = app_client.post(
        f"/api/workspaces/{home}/upload",
        data={"relative_paths": rel_paths, "parent_id": str(f1.json()["id"])},
        files=[
            ("files", ("rmsd.dat", b"#Frame RMSD\n1 0.1\n2 0.2\n", "text/plain")),
            ("files", ("rmsd.dat", b"#Frame RMSD\n1 0.15\n2 0.25\n", "text/plain")),
            ("files", ("rmsf.dat", b"#Res RMSF\n1 0.8\n2 1.1\n", "text/plain")),
        ],
    )
    assert up.status_code == 201
    uploaded = up.json()
    assert len(uploaded) == 3
    paths = {item["path"] for item in uploaded}
    assert "MD_Runs/300K/rep1/rmsd.dat" in paths
    assert "MD_Runs/300K/rep2/rmsd.dat" in paths
    assert "MD_Runs/350K/rep1/rmsf.dat" in paths

    # Path traversal in relative_paths must be rejected
    bad_up = app_client.post(
        f"/api/workspaces/{home}/upload",
        data={"relative_paths": json.dumps(["../../evil.dat"])},
        files=[("files", ("evil.dat", b"1 2\n", "text/plain"))],
    )
    assert bad_up.status_code == 400

    # Recursive search finds both rmsd.dat files
    search = app_client.get(f"/api/workspaces/{home}/nodes", params={"q": "rmsd"})
    assert search.status_code == 200
    found = search.json()["items"]
    assert len(found) == 2
    assert all("rmsd.dat" in n["name"] for n in found)

    # Download entire MD_Runs folder as ZIP
    zip_res = app_client.post(
        "/api/nodes/download-zip",
        json={"node_ids": [f1.json()["id"]]},
    )
    assert zip_res.status_code == 200
    zf = zipfile.ZipFile(io.BytesIO(zip_res.content))
    names = set(zf.namelist())
    assert "MD_Runs/300K/rep1/rmsd.dat" in names
    assert "MD_Runs/300K/rep2/rmsd.dat" in names
    assert "MD_Runs/350K/rep1/rmsf.dat" in names

    # Rename and delete folder recursively
    ren = app_client.patch(f"/api/nodes/{f1.json()['id']}", json={"name": "MD_Archive"})
    assert ren.status_code == 200
    assert ren.json()["name"] == "MD_Archive"
    del_res = app_client.delete(f"/api/nodes/{f1.json()['id']}")
    assert del_res.status_code == 200
    root_items = app_client.get(f"/api/workspaces/{home}/nodes").json()["items"]
    assert len(root_items) == 0


def test_copy_folder_into_self_descendant_rejected(app_client: TestClient):
    me = login_as(app_client, "admin", "admin123").json()
    home = me["home_workspace_id"]
    parent = app_client.post(f"/api/workspaces/{home}/folders", json={"name": "Parent"}).json()
    child = app_client.post(
        f"/api/workspaces/{home}/folders", json={"name": "Child", "parent_id": parent["id"]}
    ).json()
    bad_copy = app_client.post(
        f"/api/nodes/{parent['id']}/copy",
        json={"target_workspace_id": home, "target_parent_id": child["id"]},
    )
    assert bad_copy.status_code == 400

