import duckdb

from nirantar.ml.public_cart import cohort


def test_only_still_open_carts_become_candidates():
    with duckdb.connect() as db:
        db.execute("""
            CREATE TABLE events AS SELECT * FROM (VALUES
                (1,1,'cart',timestamp '2019-10-10'),
                (1,1,'purchase',timestamp '2019-10-10 00:30'),
                (2,2,'cart',timestamp '2019-10-12'),
                (2,2,'remove_from_cart',timestamp '2019-10-12 00:29'),
                (3,3,'cart',timestamp '2019-10-13'),
                (3,4,'purchase',timestamp '2019-10-13 01:00'),
                (4,1,'cart',timestamp '2019-10-21'),
                (5,5,'cart',timestamp '2019-10-24'),
                (5,5,'view',timestamp '2019-10-24 00:10'),
                (5,6,'cart',timestamp '2019-10-24 00:31'),
                (5,5,'purchase',timestamp '2019-10-25'),
                (6,8,'cart',timestamp '2019-10-31'),
                (7,1,'view',timestamp '2019-10-31')
            ) AS e(user_id,product_id,kind,ts)
        """)
        sample = cohort(db)
        assert sample.split.tolist() == ["already_purchased", "removed", "train", "embargo", "test", "incomplete"]
        assert sample.iloc[2].label == 0
        assert sample.iloc[4][["adds", "views", "products", "label"]].tolist() == [1, 1, 1, 1]
        assert not {"user_id", "product_id"} & set(sample.columns)
