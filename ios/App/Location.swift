import CoreLocation
import Observation

/// Telefonens position för "Nära mig". Frågas bara efter när användaren trycker på Nära mig, används bara i
/// telefonen (avstånd till konserthusen) och sparas eller skickas aldrig någonstans.
@MainActor
@Observable
final class LocationProvider: NSObject, CLLocationManagerDelegate {
    private(set) var location: CLLocation?
    private(set) var denied = false
    private(set) var locating = false

    @ObservationIgnored private let manager = CLLocationManager()

    override init() {
        super.init()
        manager.delegate = self
        manager.desiredAccuracy = kCLLocationAccuracyKilometer
        // Skärmbilder till App Store: en fast position (Wien) i stället för simulatorns
        if screenshotMode, screenshotSetting("shotNear") != nil {
            location = CLLocation(latitude: 48.2030, longitude: 16.3690)
        }
    }

    /// Ber om lov (första gången) och hämtar positionen en gång.
    func request() {
        if location != nil && screenshotMode { return }
        switch manager.authorizationStatus {
        case .notDetermined:
            locating = true
            manager.requestWhenInUseAuthorization()
        case .denied, .restricted:
            denied = true
        default:
            locating = true
            manager.requestLocation()
        }
    }

    nonisolated func locationManagerDidChangeAuthorization(_ m: CLLocationManager) {
        let status = m.authorizationStatus
        Task { @MainActor in
            switch status {
            case .authorizedWhenInUse, .authorizedAlways:
                denied = false
                if locating { manager.requestLocation() }
            case .denied, .restricted:
                denied = true
                locating = false
            default:
                break
            }
        }
    }

    nonisolated func locationManager(_ m: CLLocationManager, didUpdateLocations locations: [CLLocation]) {
        guard let l = locations.last else { return }
        Task { @MainActor in
            location = l
            locating = false
        }
    }

    nonisolated func locationManager(_ m: CLLocationManager, didFailWithError error: Error) {
        Task { @MainActor in locating = false }
    }
}

/// Radien för "Nära mig" (samma som i Android-appen och i texterna, se gen_strings_features.py).
let nearKm: Double = 50

extension House {
    var coordinate: CLLocationCoordinate2D? {
        guard let lat, let lon else { return nil }
        return CLLocationCoordinate2D(latitude: lat, longitude: lon)
    }

    /// Avstånd i km från en position, nil om huset saknar koordinater.
    func km(from l: CLLocation) -> Double? {
        guard let lat, let lon else { return nil }
        return CLLocation(latitude: lat, longitude: lon).distance(from: l) / 1000
    }
}

extension Performance {
    /// Spelas föreställningen i husets egen ort? Turnéer och gästspel på annan ort har ingen känd position.
    func atHouse(_ h: House) -> Bool {
        if venue.folded.contains("turne") { return false }
        let c = city.folded, hc = h.city.folded
        return c.isEmpty || c.contains(hc) || hc.contains(c)
    }
}

/// "< 1 km", "3,4 km", "27 km" med appens språk.
func distanceLabel(_ km: Double) -> String {
    if km < 1 { return "< 1 km" }
    let f = NumberFormatter()
    f.locale = appLocale
    f.maximumFractionDigits = km < 10 ? 1 : 0
    f.minimumFractionDigits = km < 10 ? 1 : 0
    return (f.string(from: NSNumber(value: km)) ?? "\(Int(km))") + " km"
}
