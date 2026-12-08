import csv
import pytest


@pytest.fixture
def training_csv(tmp_path):
    path = tmp_path / 'training.csv'
    with path.open('w', encoding='utf-8', newline='') as stream:
        writer = csv.writer(stream)
        writer.writerow(['url', 'label'])
        for i in range(240):
            label = i % 2
            suffix = ['', f'/{"login" if label else "about"}/{i}',
                      f'/search?q={"verify" if label else "course"}{i}'][(i // 2) % 3]
            writer.writerow([f'https://site{i}.com' + suffix, label])
    return path
