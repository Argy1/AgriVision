/// Kotak potong pilihan pengguna, TERNORMALISASI 0-1 terhadap foto asli (setelah orientasi
/// EXIF) -- dikirim ke ml-service sebagai `crop_box` (docs/04-api-contract.md). Foto asli tetap
/// yang diunggah; ml-service menilai rata-rata foto utuh + potongan dan menghitung luas bercak
/// pada potongan.
class CropBox {
  const CropBox({required this.x, required this.y, required this.width, required this.height});

  final double x;
  final double y;
  final double width;
  final double height;

  Map<String, double> toJson() => {'x': x, 'y': y, 'width': width, 'height': height};
}
