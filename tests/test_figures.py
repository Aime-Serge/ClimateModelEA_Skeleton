from climatemodelea import figures, style


def test_all_figures_written(processed, trained, tmp_path):
    models_dir, _ = trained
    written = figures.run(processed, models_dir, tmp_path)
    names = sorted(p.name for p in written)
    assert names == ["fig_emissions.png", "fig_rainfall.png", "fig_temperature_anomaly.png",
                     "fig_temperature_stripes.png"]
    assert all(p.stat().st_size > 10_000 for p in written)


def test_figures_without_models(processed, tmp_path):
    assert len(figures.run(processed, None, tmp_path)) == 4


def test_style_file_ships_with_package():
    assert style.STYLE_FILE.exists()
    cmap, norm = style.temp_cmap()
    assert cmap.N == len(style.TEMP_DIVERGING) == norm.Ncmap
