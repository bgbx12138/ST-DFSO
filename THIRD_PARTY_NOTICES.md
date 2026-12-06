# Third-party material and sources

The project licence applies to the authors' code and original research outputs. Upstream materials and dependencies retain their own terms.

## Environmental data

- E.U. Copernicus Marine Service Information. The processed wave-height grids for the figure and the hindcast inputs use the Global Ocean Waves Analysis and Forecast product (version 202411). Surface current and static bathymetry use the Global Ocean Physics Analysis and Forecast product (versions 202406 and 202211). Dataset IDs, variables, request bounds and dates are recorded in the input manifest. [Waves](https://doi.org/10.48670/moi-00017) · [Physics](https://doi.org/10.48670/moi-00016) · [Copernicus acknowledgement and citation guidance](https://help.marine.copernicus.eu/en/articles/4444611-citing-copernicus-marine-products-and-services)
- The prepared wind fields use the NOAA NCEP Global Forecast System 0.25° archive, 00 UTC operational forecasts at leads 0 to 144 h. Values are interpolated to the experiment grid. [NOAA GFS](https://registry.opendata.aws/noaa-gfs-bdp-pds/)
- ETOPO 2022 supplies display bathymetry for the study-area figure. Historic NOAA National Data Buoy Center records supply the matched wave observations used in the study-area documentation. [NOAA ETOPO 2022](https://doi.org/10.25921/fd45-gt74) · [NDBC historical data](https://www.ndbc.noaa.gov/historical_data.shtml)

## Vessel model

The SHA-256 manifest in config/model_files.json identifies the numerical inputs and source records used by the model. They include small fixed numerical assets and transcriptions of published measurements. Retain the original scientific citations in derivative work.

- Sadat-Hosseini et al. (2015), *CFD and Potential Flow Simulations of Fully Appended Free Running 5415M in Irregular Waves*, supplies 5415M model-test values, controller settings and the propeller curve. [WMTC paper](https://doi.org/10.5957/WMTC-2015-152)
- Published hull hydrodynamic derivatives are from Franceschi et al. (2021). Benchmark measurements recorded in the model assets also include the regular-wave and prescribed-control comparisons reported by Stern and co-authors.
- Blendermann (1993), *Schiffsform und Windlast*, Report 533, provides the wind-load model and destroyer coefficients. Patil et al. (2021) provides the projected areas and propeller diameter for DTMB 5415. [Blendermann](https://tore.tuhh.de/entities/publication/a23d3a01-c309-43e1-9849-4d39de41392b) · [Patil et al.](https://doi.org/10.21278/brod72102)

## Software

Maven obtains Jackson 2.18.3 under Apache License 2.0. Python dependencies are installed from their own distributions and retain their upstream licences and notices. The wgrib2 tool is obtained separately from NOAA or a compatible distribution. [Jackson](https://github.com/FasterXML/jackson-databind) · [wgrib2](https://www.cpc.ncep.noaa.gov/products/wesley/wgrib2/)
