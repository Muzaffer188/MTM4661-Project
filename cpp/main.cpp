//main.cpp : CSV okuma, zaman olcumu, ozet ciktisi
//
// Kullanim:  ./matching orders.csv       -> tek satir ozet
//            ./matching orders.csv -v    -> once tum islemler, sonra ozet (dogruluk testi icin)

#include <iostream>
#include <fstream>
#include <sstream>
#include <string>
#include <vector>
#include <memory>
#include <chrono>
#include <cstring>
#include <iomanip>

#include "LimitOrder.h"
#include "MarketOrder.h"
#include "OrderBook.h"

using namespace std;

// CSV bicimi: id,side,type,price,quantity (ilk satir baslik)
bool readOrders(const string &path, vector<unique_ptr<Order>> &orders)
{
    ifstream file(path);
    if (!file)
        return false;

    string line;
    getline(file, line);          // baslik satirini atla

    long seqNo = 0;
    while (getline(file, line))
    {
        if (line.empty())
            continue;

        stringstream ss(line);
        string idStr, sideStr, typeStr, priceStr, qtyStr;
        getline(ss, idStr, ',');
        getline(ss, sideStr, ',');
        getline(ss, typeStr, ',');
        getline(ss, priceStr, ',');
        getline(ss, qtyStr, ',');

        int id = stoi(idStr);
        Side side = (sideStr[0] == 'B') ? Side::BUY : Side::SELL;
        int price = stoi(priceStr);
        int quantity = stoi(qtyStr);
        seqNo++;                  // seqNo = dosyadaki satir sirasi

        if (typeStr[0] == 'L')
            orders.push_back(make_unique<LimitOrder>(id, side, quantity, seqNo, price));
        else
            orders.push_back(make_unique<MarketOrder>(id, side, quantity, seqNo));
    }
    return true;
}

int main(int argc, char *argv[])
{
    if (argc < 2)
    {
        cout << "Usage: " << argv[0] << " orders.csv [-v]" << endl;
        return 1;
    }

    bool verbose = (argc >= 3 && strcmp(argv[2], "-v") == 0);

    // 1) Once tum dosyayi oku (eslestirme suresine katilmaz, ayri raporlanir)
    vector<unique_ptr<Order>> orders;
    auto readStart = chrono::steady_clock::now();
    if (!readOrders(argv[1], orders))
    {
        cout << "Cannot open file: " << argv[1] << endl;
        return 1;
    }
    auto readEnd = chrono::steady_clock::now();
    double readMs = chrono::duration<double, milli>(readEnd - readStart).count();
    long N = (long)orders.size();

    OrderBook book;
    vector<Trade> allTrades;      // yalnizca -v modunda doldurulur

    // 2) Yalnizca eslestirme dongusunu olc (dongude cout yok)
    auto start = chrono::steady_clock::now();

    for (long i = 0; i < N; i++)
    {
        vector<Trade> result = book.addOrder(move(orders[i]));
        if (verbose)
            allTrades.insert(allTrades.end(), result.begin(), result.end());
    }

    auto end = chrono::steady_clock::now();
    double timeMs = chrono::duration<double, milli>(end - start).count();

    // 3) Cikti Python ile ayni bicimde yazilir
    if (verbose)
    {
        for (const Trade &t : allTrades)
            cout << "TRADE buyer=" << t.buyerId << " seller=" << t.sellerId
                 << " price=" << t.price << " quantity=" << t.quantity << endl;
    }

    cout << fixed << setprecision(1);
    cout << "N=" << N
         << " time_ms=" << timeMs
         << " trades=" << book.getTradeCount()
         << " volume=" << book.getTotalVolume()
         << " remaining_bids=" << book.getBidCount()
         << " remaining_asks=" << book.getAskCount()
         << " read_ms=" << readMs << endl;

    return 0;
}
