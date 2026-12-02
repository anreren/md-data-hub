import numpy as np
from fastapi.testclient import TestClient
from tests.conftest import login_as


def _upload_dat(client: TestClient, ws_id: int, filename: str, rows: list[tuple[float, float]]) -> dict:
    lines = ["#Frame RMSD"] + [f"{x} {y}" for x, y in rows]
    content = ("\n".join(lines) + "\n").encode("utf-8")
    res = client.post(
        f"/api/workspaces/{ws_id}/upload",
        files=[("files", (filename, content, "text/plain"))],
    )
    assert res.status_code == 201
    return res.json()[0]


def test_plot_query_scaling_rolling_lttb_and_distributions(app_client: TestClient):
    me = login_as(app_client, "admin", "admin123").json()
    home = me["home_workspace_id"]

    # 20,000 points with a clear spike at x=10000
    xs = np.arange(20000, dtype=float)
    ys = np.sin(xs / 500.0) + 2.0
    ys[10000] = 9.5
    big_node = _upload_dat(app_client, home, "big_rmsd.dat", list(zip(xs.tolist(), ys.tolist())))

    # Preview mode downsamples to <= 15,000 and applies scaling (frames->ns, A->nm) + rolling mean
    res = app_client.post(
        "/api/plots/query",
        json={
            "mode": "preview",
            "series": [
                {
                    "series_id": "s1",
                    "node_id": big_node["id"],
                    "x_col": "Frame",
                    "y_col": "RMSD",
                    "x_scale": 0.001,
                    "y_scale": 0.1,
                    "rolling_window": 1,
                    "chart_type": "line",
                }
            ],
        },
    )
    assert res.status_code == 200
    body = res.json()
    s1 = body["series"]["s1"]
    assert s1["raw_point_count"] == 20000
    assert s1["downsampled"] is True
    assert len(s1["x"]) <= 15000
    assert abs(s1["x"][0] - 0.0) < 1e-6
    assert abs(s1["x"][-1] - 19.999) < 1e-3
    # Peak preserved by LTTB (~0.95 after y_scale=0.1)
    assert max(s1["y"]) > 0.9

    # Export mode with 20,000 total vertices (<= 50,000) returns 100% raw points
    exp_res = app_client.post(
        "/api/plots/query",
        json={
            "mode": "export",
            "series": [
                {
                    "series_id": "s1",
                    "node_id": big_node["id"],
                    "x_col": "Frame",
                    "y_col": "RMSD",
                    "chart_type": "line",
                }
            ],
        },
    )
    assert exp_res.status_code == 200
    exp_s1 = exp_res.json()["series"]["s1"]
    assert exp_s1["downsampled"] is False
    assert len(exp_s1["x"]) == 20000

    # Histogram / Boxplot computed on 100% raw data
    dist_res = app_client.post(
        "/api/plots/query",
        json={
            "mode": "preview",
            "series": [
                {
                    "series_id": "h1",
                    "node_id": big_node["id"],
                    "x_col": "Frame",
                    "y_col": "RMSD",
                    "chart_type": "histogram",
                    "histogram_bins": 20,
                },
                {
                    "series_id": "b1",
                    "node_id": big_node["id"],
                    "x_col": "Frame",
                    "y_col": "RMSD",
                    "chart_type": "box",
                },
            ],
        },
    )
    assert dist_res.status_code == 200
    h1 = dist_res.json()["series"]["h1"]
    assert sum(h1["histogram"]["counts"]) == 20000
    b1 = dist_res.json()["series"]["b1"]
    assert b1["summary"]["count"] == 20000
    assert b1["summary"]["max"] == 9.5


def test_replica_mean_sd_aligned_and_unaligned_and_isolation(app_client: TestClient):
    me = login_as(app_client, "admin", "admin123").json()
    home = me["home_workspace_id"]

    # Aligned replicas
    r1 = _upload_dat(app_client, home, "r1.dat", [(0, 1.0), (1, 2.0), (2, 3.0)])
    r2 = _upload_dat(app_client, home, "r2.dat", [(0, 3.0), (1, 4.0), (2, 5.0)])
    # Unaligned replica (different grid/length)
    r3 = _upload_dat(app_client, home, "r3.dat", [(0.5, 2.0), (1.5, 4.0), (2.5, 6.0)])

    aligned_res = app_client.post(
        "/api/plots/query",
        json={
            "mode": "preview",
            "series": [
                {"series_id": "s1", "node_id": r1["id"], "x_col": "Frame", "y_col": "RMSD", "group_id": "300K"},
                {"series_id": "s2", "node_id": r2["id"], "x_col": "Frame", "y_col": "RMSD", "group_id": "300K"},
            ],
            "groups": [{"group_id": "300K", "enabled": True}],
        },
    )
    assert aligned_res.status_code == 200
    g_aligned = aligned_res.json()["groups"]["300K"]
    assert g_aligned["interpolated"] is False
    assert g_aligned["mean"] == [2.0, 3.0, 4.0]
    assert all(abs(sd - 1.0) < 1e-6 for sd in g_aligned["sd"])

    unaligned_res = app_client.post(
        "/api/plots/query",
        json={
            "mode": "preview",
            "series": [
                {"series_id": "s1", "node_id": r1["id"], "x_col": "Frame", "y_col": "RMSD", "group_id": "350K"},
                {"series_id": "s3", "node_id": r3["id"], "x_col": "Frame", "y_col": "RMSD", "group_id": "350K"},
            ],
            "groups": [{"group_id": "350K", "enabled": True}],
        },
    )
    assert unaligned_res.status_code == 200
    g_unaligned = unaligned_res.json()["groups"]["350K"]
    assert g_unaligned["interpolated"] is True
    assert g_unaligned["x"][0] >= 0.5
    assert g_unaligned["x"][-1] <= 2.0

    # Unauthorized user cannot query admin's private file
    app_client.post(
        "/api/users",
        json={"username": "outsider", "display_name": "Outsider", "password": "pw1234", "role": "user"},
    )
    app_client.post("/api/auth/logout")
    assert login_as(app_client, "outsider", "pw1234").status_code == 200
    forbidden = app_client.post(
        "/api/plots/query",
        json={
            "mode": "preview",
            "series": [{"series_id": "s1", "node_id": r1["id"], "x_col": "Frame", "y_col": "RMSD"}],
        },
    )
    assert forbidden.status_code == 403


def test_replica_concat_continue_curve(app_client: TestClient):
    me = login_as(app_client, "admin", "admin123").json()
    home = me["home_workspace_id"]

    r1 = _upload_dat(app_client, home, "rep1.dat", [(0.0, 1.0), (50.0, 1.5), (100.0, 2.0)])
    r2 = _upload_dat(app_client, home, "rep2.dat", [(0.0, 2.2), (50.0, 2.4), (100.0, 2.6)])
    r3 = _upload_dat(app_client, home, "rep3.dat", [(0.0, 2.8), (50.0, 3.0), (100.0, 3.2)])

    # Shifted X concatenation: 0..100 -> 100..200 -> 200..300
    res = app_client.post(
        "/api/plots/query",
        json={
            "mode": "preview",
            "series": [
                {"series_id": "s1", "node_id": r1["id"], "x_col": "Frame", "y_col": "RMSD", "group_id": "300K"},
                {"series_id": "s2", "node_id": r2["id"], "x_col": "Frame", "y_col": "RMSD", "group_id": "300K"},
                {"series_id": "s3", "node_id": r3["id"], "x_col": "Frame", "y_col": "RMSD", "group_id": "300K"},
            ],
            "groups": [{"group_id": "300K", "enabled": True, "mode": "concat", "concat_shift_x": True}],
        },
    )
    assert res.status_code == 200
    g = res.json()["groups"]["300K"]
    assert g["mode"] == "concat"
    assert g["x"][0] == 0.0
    assert g["x"][-1] == 300.0
    assert len(g["x"]) == 9
    assert [b["x"] for b in g["boundaries"]] == [100.0, 200.0]
    assert len(g["segments"]) == 3
    assert g["segments"][1]["x"][0] == 100.0
    assert g["segments"][2]["x"][-1] == 300.0

    # Keep original X mode
    res_keep = app_client.post(
        "/api/plots/query",
        json={
            "mode": "preview",
            "series": [
                {"series_id": "s1", "node_id": r1["id"], "x_col": "Frame", "y_col": "RMSD", "group_id": "300K"},
                {"series_id": "s2", "node_id": r2["id"], "x_col": "Frame", "y_col": "RMSD", "group_id": "300K"},
            ],
            "groups": [{"group_id": "300K", "enabled": True, "mode": "concat", "concat_shift_x": False}],
        },
    )
    assert res_keep.status_code == 200
    g_keep = res_keep.json()["groups"]["300K"]
    assert g_keep["segments"][1]["x"][0] == 0.0

