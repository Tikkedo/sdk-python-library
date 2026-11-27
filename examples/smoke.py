"""Prueba de humo de solo lectura contra una API real (no emite comprobantes).

Uso:
    TIKKEDO_API_KEY=tk_test_... TIKKEDO_BASE_URL=http://localhost:8090 python examples/smoke.py
"""

import tikkedo


def main() -> None:
    with tikkedo.Tikkedo(max_retries=1) as client:
        page = client.documents.list(limit=5)
        print(f"documentos en la página: {len(page['data'])}, hasMore={page['hasMore']}")
        for doc in page["data"]:
            print(f"  {doc['number']:<14} {doc['status']:<28} {doc['totals']['total']}")
        total = sum(1 for _ in client.documents.list_auto_paging(limit=100))
        print(f"documentos en total (auto paginación): {total}")
        print(f"webhook endpoints activos: {len(client.webhook_endpoints.list()['data'])}")


if __name__ == "__main__":
    main()
