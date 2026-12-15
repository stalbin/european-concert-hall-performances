import CoreLocation
import MapKit
import SwiftUI

/// Ett konserthus på kartan med de konserter som filtren visar.
struct MapPlace: Identifiable, Hashable {
    let house: House
    let coordinate: CLLocationCoordinate2D
    let items: [Performance]
    var id: String { house.id }

    static func == (a: MapPlace, b: MapPlace) -> Bool { a.id == b.id && a.items.count == b.items.count }
    func hash(into h: inout Hasher) { h.combine(id) }
}

/// Kartan: en markör per konserthus med konserter i filtren. Tryck på en markör för husets konserter.
struct MapTab: View {
    @Environment(AppModel.self) private var model
    @Environment(LocationProvider.self) private var location
    @Environment(\.openURL) private var openURL
    @State private var position: MapCameraPosition = .region(MapTab.europe)
    @State private var selection: String?
    @State private var fitted = ""

    static let europe = MKCoordinateRegion(center: CLLocationCoordinate2D(latitude: 52.0, longitude: 15.0),
                                           span: MKCoordinateSpan(latitudeDelta: 30, longitudeDelta: 40))

    private var places: [MapPlace] {
        guard let s = model.schedule else { return [] }
        var byHouse: [String: [Performance]] = [:]
        var order: [String] = []
        for p in model.visible {
            guard let h = s.houseById[p.houseId], h.coordinate != nil, p.atHouse(h) else { continue }
            if byHouse[h.id] == nil { order.append(h.id) }
            byHouse[h.id, default: []].append(p)
        }
        return order.compactMap { id in
            guard let h = s.houseById[id], let c = h.coordinate, let items = byHouse[id] else { return nil }
            return MapPlace(house: h, coordinate: c, items: items)
        }
    }

    var body: some View {
        let all = places
        NavigationStack {
            Map(position: $position, selection: $selection) {
                UserAnnotation()
                ForEach(all) { p in
                    Marker(p.house.name(for: appLang), systemImage: "music.note", coordinate: p.coordinate)
                        .tint(p.house.approx ? Color.appDim : Color.appPrimary)
                        .tag(p.id)
                }
            }
            .mapStyle(.standard(pointsOfInterest: .excludingAll))
            .mapControls {
                MapUserLocationButton()
                MapCompass()
                MapScaleView()
            }
            .safeAreaInset(edge: .top, spacing: 0) {
                VStack(alignment: .leading, spacing: 6) {
                    HStack {
                        Text(all.isEmpty ? L("map_none") : L("map_houses", all.count))
                            .font(.caption).foregroundStyle(Color.appDim)
                        Spacer()
                        Button { nearMe() } label: {
                            Label(location.locating ? L("locating") : L("near_me"), systemImage: "location.fill")
                                .font(.subheadline.weight(.medium))
                        }
                        .buttonStyle(.borderedProminent)
                        .controlSize(.small)
                    }
                    if location.denied {
                        Text(L("location_denied")).font(.caption2).foregroundStyle(Color.appDim)
                    }
                }
                .padding(.horizontal, 16).padding(.vertical, 8)
                .background(.bar)
            }
            .navigationTitle(L("tab_map"))
            .navigationBarTitleDisplayMode(.inline)
            .toolbarBackground(Color.appBar, for: .navigationBar)
            .toolbarBackground(.visible, for: .navigationBar)
            .toolbarColorScheme(.dark, for: .navigationBar)
            .sheet(item: Binding(get: { all.first { $0.id == selection } }, set: { if $0 == nil { selection = nil } })) { p in
                PlaceSheet(place: p, location: location.location, openURL: openURL)
            }
            .onAppear { fitIfNeeded(all) }
            .onChange(of: model.visibleCount) { fitIfNeeded(places) }
            .onChange(of: location.location) {
                if let l = location.location { zoom(to: l.coordinate) }
            }
        }
    }

    private func nearMe() {
        if let l = location.location { zoom(to: l.coordinate) }
        location.request()
    }

    private func zoom(to c: CLLocationCoordinate2D) {
        withAnimation {
            position = .region(MKCoordinateRegion(center: c, latitudinalMeters: nearKm * 2200, longitudinalMeters: nearKm * 2200))
        }
    }

    /// När filtren ändras (t.ex. valda hus eller Nära mig) visas alla deras hus; annars hela Europa.
    private func fitIfNeeded(_ all: [MapPlace]) {
        let narrowed = !model.selectedHouses.isEmpty || model.near != nil || !model.city.isEmpty
        let key = "\(model.selectedHouses.sorted())|\(model.near != nil)|\(model.city)|\(all.count)"
        guard key != fitted, !all.isEmpty else { return }
        fitted = key
        guard narrowed else {
            position = .region(Self.europe)
            return
        }
        let lats = all.map(\.coordinate.latitude), lons = all.map(\.coordinate.longitude)
        position = .region(MKCoordinateRegion(
            center: CLLocationCoordinate2D(latitude: (lats.min()! + lats.max()!) / 2, longitude: (lons.min()! + lons.max()!) / 2),
            span: MKCoordinateSpan(latitudeDelta: max(0.15, (lats.max()! - lats.min()!) * 1.4),
                                   longitudeDelta: max(0.15, (lons.max()! - lons.min()!) * 1.4))))
    }
}

/// Föreställningarna i ett hus, som en halv skärm ovanpå kartan.
private struct PlaceSheet: View {
    let place: MapPlace
    let location: CLLocation?
    let openURL: OpenURLAction
    @Environment(AppModel.self) private var model
    @Environment(\.dismiss) private var dismiss
    @State private var calendarFor: Performance?

    var body: some View {
        NavigationStack {
            List {
                if place.house.approx {
                    Text(L("map_approx", cityLabel(place.house.city)))
                        .font(.caption).foregroundStyle(Color.appDim)
                        .listRowSeparator(.hidden).listRowBackground(Color.clear)
                }
                ForEach(place.items) { p in
                    PerformanceCard(p: p, house: place.house,
                                    text: model.texts[p.url] ?? model.texts[p.url(for: appLang)],
                                    onOpen: { open(p, tickets: $0) }, onCalendar: { calendarFor = p },
                                    distance: location.flatMap { place.house.km(from: $0) }, showDate: true)
                        .listRowInsets(EdgeInsets(top: 4, leading: 12, bottom: 4, trailing: 12))
                        .listRowSeparator(.hidden)
                        .listRowBackground(Color.clear)
                }
            }
            .listStyle(.plain)
            .scrollContentBackground(.hidden)
            .background(Color.appBackground)
            .navigationTitle(place.house.name(for: appLang))
            .navigationBarTitleDisplayMode(.inline)
            .toolbar { ToolbarItem(placement: .confirmationAction) { Button(L("close")) { dismiss() } } }
            .sheet(item: $calendarFor) { p in
                CalendarSheet(performance: p, house: place.house) { calendarFor = nil }.ignoresSafeArea()
            }
        }
        .presentationDetents([.medium, .large])
    }

    private func open(_ p: Performance, tickets: Bool) {
        openLink(for: p, house: place.house, tickets: tickets, openURL: openURL)
    }
}

/// Tryck på kortet: föreställningens egen sida (info), annars biljettsidan, annars husets webbplats.
/// Biljettknappen: biljettsidan i första hand.
func openLink(for p: Performance, house: House?, tickets: Bool, openURL: OpenURLAction) {
    let info = p.url(for: appLang)
    let web = house?.web ?? ""
    let order = tickets ? [p.ticketUrl, info, web] : [info, p.ticketUrl, web]
    guard let link = order.first(where: { !$0.isEmpty }) else { return }
    let url = URL(string: link) ?? link.addingPercentEncoding(withAllowedCharacters: .urlQueryAllowed).flatMap { URL(string: $0) }
    if let url { openURL(url) }
}
